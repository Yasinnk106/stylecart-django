"""
URL configuration for stylecart project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.0/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.conf import settings
from django.conf.urls.static import static
from django.urls import path
from store.views import (
    add_to_cart,
    cart_page,
    checkout_page,
    home,
    kids_products,
    login_page,
    men_products,
    my_orders_page,
    order_success_page,
    product_detail,
    add_review,
    remove_from_cart,
    search_products,
    signup_page,
    logout_page,
    toggle_wishlist,
    update_cart_quantity,
    wishlist_page,
    women_products,
)

urlpatterns = [
    path('', home, name='home'),
    path('search/', search_products, name='search_products'),
    path('men', men_products, name='men_products'),
    path('women', women_products, name='women_products'),
    path('kids', kids_products, name='kids_products'),
    path('product/<int:product_id>/', product_detail, name='product_detail'),
    path('product/<int:product_id>/review/', add_review, name='add_review'),
    path('cart/', cart_page, name='cart'),
    path('checkout/', checkout_page, name='checkout'),
    path('order-success/', order_success_page, name='order_success'),
    path('cart/add/<int:product_id>/', add_to_cart, name='add_to_cart'),
    path('cart/update/<int:product_id>/', update_cart_quantity, name='update_cart_quantity'),
    path('cart/remove/<int:product_id>/', remove_from_cart, name='remove_from_cart'),
    path('signup/', signup_page, name='signup'),
    path('login/', login_page, name='login'),
    path('logout/', logout_page, name='logout'),
    path('my-orders/', my_orders_page, name='my_orders'),
    path('wishlist/', wishlist_page, name='wishlist'),
    path('wishlist/toggle/<int:product_id>/', toggle_wishlist, name='toggle_wishlist'),
    path('admin/', admin.site.urls),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
