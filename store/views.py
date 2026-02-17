from decimal import Decimal, InvalidOperation

from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.contrib.auth.models import User

from .models import Order, OrderItem, Product, Review, WishlistItem


CATEGORY_VALUES = {"men", "women", "kids"}


def _get_cart(request):
    cart = request.session.get("cart")
    if not isinstance(cart, dict):
        cart = {}
        request.session["cart"] = cart
    return cart


def _build_cart_items(request):
    cart = _get_cart(request)
    product_ids = [int(product_id) for product_id in cart.keys()]
    products = Product.objects.filter(id__in=product_ids)
    products_by_id = {str(product.id): product for product in products}

    cart_items = []
    grand_total = Decimal("0.00")

    for product_id, quantity in cart.items():
        product = products_by_id.get(product_id)
        if not product:
            continue

        item_total = product.price * quantity
        grand_total += item_total
        cart_items.append(
            {
                "product": product,
                "quantity": quantity,
                "item_total": item_total,
            }
        )

    return cart_items, grand_total


def _cart_count(request):
    cart = _get_cart(request)
    total = 0
    for quantity in cart.values():
        try:
            total += int(quantity)
        except (TypeError, ValueError):
            continue
    return total


def _wishlist_product_ids(request, products):
    if not request.user.is_authenticated:
        return set()
    product_ids = [product.id for product in products]
    if not product_ids:
        return set()
    return set(
        WishlistItem.objects.filter(user=request.user, product_id__in=product_ids)
        .values_list("product_id", flat=True)
    )


def home(request):
    products = Product.objects.all()
    wishlist_product_ids = _wishlist_product_ids(request, products)
    return render(
        request,
        "store/home.html",
        {
            "products": products,
            "page_title": "All Products",
            "active_page": "home",
            "wishlist_product_ids": wishlist_product_ids,
        },
    )


def search_products(request):
    query = request.GET.get("q", "").strip()
    products = Product.objects.none()

    if query:
        products = Product.objects.filter(name__icontains=query)
    wishlist_product_ids = _wishlist_product_ids(request, products)

    return render(
        request,
        "store/search_results.html",
        {
            "products": products,
            "query": query,
            "wishlist_product_ids": wishlist_product_ids,
            "active_page": "",
        },
    )


def _filtered_category_context(request, default_category):
    selected_category = request.GET.get("category", default_category).strip().lower()
    if selected_category not in CATEGORY_VALUES:
        selected_category = default_category

    products = Product.objects.filter(category=selected_category)
    min_price = request.GET.get("min_price", "").strip()
    max_price = request.GET.get("max_price", "").strip()

    if min_price:
        try:
            products = products.filter(price__gte=Decimal(min_price))
        except (InvalidOperation, ValueError):
            min_price = ""

    if max_price:
        try:
            products = products.filter(price__lte=Decimal(max_price))
        except (InvalidOperation, ValueError):
            max_price = ""

    wishlist_product_ids = _wishlist_product_ids(request, products)

    page_titles = {"men": "Men", "women": "Women", "kids": "Kids"}
    return {
        "products": products,
        "page_title": page_titles[selected_category],
        "active_page": selected_category,
        "selected_category": selected_category,
        "min_price": min_price,
        "max_price": max_price,
        "wishlist_product_ids": wishlist_product_ids,
    }


def men_products(request):
    return render(request, "store/category_products.html", _filtered_category_context(request, "men"))


def women_products(request):
    return render(request, "store/category_products.html", _filtered_category_context(request, "women"))


def kids_products(request):
    return render(request, "store/category_products.html", _filtered_category_context(request, "kids"))


def product_detail(request, product_id):
    product = get_object_or_404(Product, id=product_id)
    reviews = product.reviews.select_related("user").order_by("-created_at")
    user_review = None
    if request.user.is_authenticated:
        user_review = product.reviews.filter(user=request.user).first()

    return render(
        request,
        "store/product_detail.html",
        {
            "product": product,
            "reviews": reviews,
            "user_review": user_review,
            "active_page": product.category,
        },
    )


def add_to_cart(request, product_id):
    if request.method != "POST":
        return redirect("product_detail", product_id=product_id)

    product = get_object_or_404(Product, id=product_id)
    cart = _get_cart(request)
    product_key = str(product.id)
    cart[product_key] = cart.get(product_key, 0) + 1
    request.session["cart"] = cart
    request.session.modified = True

    next_url = request.POST.get("next") or request.META.get("HTTP_REFERER")
    if next_url:
        return redirect(next_url)
    return redirect("cart")


def update_cart_quantity(request, product_id):
    if request.method != "POST":
        return JsonResponse({"success": False, "error": "Method not allowed."}, status=405)

    cart = _get_cart(request)
    product_key = str(product_id)

    try:
        quantity = int(request.POST.get("quantity", "1"))
    except ValueError:
        quantity = 1

    if quantity < 1:
        quantity = 1

    if product_key in cart:
        cart[product_key] = quantity
        request.session["cart"] = cart
        request.session.modified = True
    else:
        return JsonResponse({"success": False, "error": "Item not found in cart."}, status=404)

    product = Product.objects.filter(id=product_id).first()
    if not product:
        return JsonResponse({"success": False, "error": "Product not found."}, status=404)

    item_total = product.price * quantity
    _, grand_total = _build_cart_items(request)

    return JsonResponse(
        {
            "success": True,
            "quantity": quantity,
            "item_total": f"{item_total:.2f}",
            "grand_total": f"{grand_total:.2f}",
            "cart_item_count": _cart_count(request),
        }
    )


def cart_page(request):
    cart_items, grand_total = _build_cart_items(request)

    return render(
        request,
        "store/cart.html",
        {
            "cart_items": cart_items,
            "grand_total": grand_total,
            "active_page": "cart",
        },
    )


def checkout_page(request):
    cart_items, grand_total = _build_cart_items(request)
    if not cart_items:
        return redirect("cart")

    form_data = {
        "customer_name": request.user.username if request.user.is_authenticated else "",
        "email": request.user.email if request.user.is_authenticated else "",
        "address": "",
        "payment_method": "cod",
        "card_number": "",
        "card_name": "",
        "card_expiry": "",
        "card_cvv": "",
    }
    error_message = ""

    if request.method == "POST":
        form_data = {
            "customer_name": request.POST.get("customer_name", "").strip(),
            "email": request.POST.get("email", "").strip(),
            "address": request.POST.get("address", "").strip(),
            "payment_method": request.POST.get("payment_method", "").strip(),
            "card_number": request.POST.get("card_number", "").strip(),
            "card_name": request.POST.get("card_name", "").strip(),
            "card_expiry": request.POST.get("card_expiry", "").strip(),
            "card_cvv": request.POST.get("card_cvv", "").strip(),
        }

        required_keys = ["customer_name", "email", "address", "payment_method"]
        if not all(form_data[key] for key in required_keys):
            error_message = "Please fill in all checkout fields."
        elif form_data["payment_method"] not in {"card", "upi", "cod"}:
            error_message = "Please select a valid payment method."
        elif form_data["payment_method"] == "card" and not all(
            form_data[key] for key in ["card_number", "card_name", "card_expiry", "card_cvv"]
        ):
            error_message = "Please fill in all card details."
        else:
            with transaction.atomic():
                order = Order.objects.create(
                    user=request.user if request.user.is_authenticated else None,
                    customer_name=form_data["customer_name"],
                    email=form_data["email"],
                    address=form_data["address"],
                    total_price=grand_total,
                )
                for item in cart_items:
                    OrderItem.objects.create(
                        order=order,
                        product=item["product"],
                        quantity=item["quantity"],
                        price=item["product"].price,
                    )

            request.session["cart"] = {}
            request.session.modified = True
            return redirect("order_success")

    return render(
        request,
        "store/checkout.html",
        {
            "cart_items": cart_items,
            "grand_total": grand_total,
            "form_data": form_data,
            "error_message": error_message,
            "active_page": "cart",
        },
    )


def order_success_page(request):
    return render(
        request,
        "store/order_success.html",
        {"active_page": "cart"},
    )


def signup_page(request):
    error_message = ""

    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        email = request.POST.get("email", "").strip()
        password = request.POST.get("password", "")
        confirm_password = request.POST.get("confirm_password", "")

        if not username or not email or not password or not confirm_password:
            error_message = "Please fill in all fields."
        elif password != confirm_password:
            error_message = "Passwords do not match."
        elif User.objects.filter(username=username).exists():
            error_message = "Username is already taken."
        else:
            user = User.objects.create_user(
                username=username, email=email, password=password
            )
            login(request, user)
            return redirect("home")

    return render(
        request,
        "store/signup.html",
        {"error_message": error_message, "active_page": ""},
    )


def login_page(request):
    error_message = ""

    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")
        user = authenticate(request, username=username, password=password)
        if user is None:
            error_message = "Invalid username or password."
        else:
            login(request, user)
            return redirect("home")

    return render(
        request,
        "store/login.html",
        {"error_message": error_message, "active_page": ""},
    )


def logout_page(request):
    logout(request)
    return redirect("home")


@login_required(login_url="login")
def my_orders_page(request):
    orders = Order.objects.filter(user=request.user).prefetch_related(
        "items__product"
    ).order_by("-created_at")
    order_data = []

    for order in orders:
        items = []
        for item in order.items.all():
            items.append(
                {
                    "product_name": item.product.name,
                    "price": item.price,
                    "quantity": item.quantity,
                    "subtotal": item.price * item.quantity,
                }
            )
        order_data.append({"order": order, "items": items})

    return render(
        request,
        "store/my_orders.html",
        {"order_data": order_data, "active_page": ""},
    )


@login_required(login_url="login")
def toggle_wishlist(request, product_id):
    if request.method != "POST":
        return redirect("wishlist")

    product = get_object_or_404(Product, id=product_id)
    wishlist_item = WishlistItem.objects.filter(user=request.user, product=product).first()
    if wishlist_item:
        wishlist_item.delete()
    else:
        WishlistItem.objects.create(user=request.user, product=product)

    next_url = request.POST.get("next") or request.META.get("HTTP_REFERER")
    if next_url:
        return redirect(next_url)
    return redirect("wishlist")


@login_required(login_url="login")
def wishlist_page(request):
    wishlist_items = (
        WishlistItem.objects.filter(user=request.user)
        .select_related("product")
        .order_by("-created_at")
    )
    products = [item.product for item in wishlist_items]
    wishlist_product_ids = {product.id for product in products}
    return render(
        request,
        "store/wishlist.html",
        {
            "products": products,
            "wishlist_product_ids": wishlist_product_ids,
            "active_page": "",
        },
    )


@login_required(login_url="login")
def add_review(request, product_id):
    if request.method != "POST":
        return redirect("product_detail", product_id=product_id)

    product = get_object_or_404(Product, id=product_id)

    try:
        rating = int(request.POST.get("rating", "0"))
    except ValueError:
        rating = 0

    comment = request.POST.get("comment", "").strip()

    if rating not in {1, 2, 3, 4, 5} or not comment:
        return redirect("product_detail", product_id=product_id)

    Review.objects.update_or_create(
        user=request.user,
        product=product,
        defaults={"rating": rating, "comment": comment},
    )
    return redirect("product_detail", product_id=product_id)


def remove_from_cart(request, product_id):
    if request.method != "POST":
        return redirect("cart")

    cart = _get_cart(request)
    product_key = str(product_id)
    if product_key in cart:
        del cart[product_key]
        request.session["cart"] = cart
        request.session.modified = True
    return redirect("cart")
