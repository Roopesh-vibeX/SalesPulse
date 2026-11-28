from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .apriori import run_apriori
from .models import Category, Customer, Order, OrderItem, Product


def make_product(name="Bread", price="40.00", stock=100):
    category, _ = Category.objects.get_or_create(name="Grocery")
    return Product.objects.create(
        name=name, category=category, price=Decimal(price), stock=stock
    )


class LoginProtectionTests(TestCase):
    """TC-01 to TC-03: only logged-in users can see the dashboard."""

    def test_dashboard_redirects_when_logged_out(self):
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response.url)

    def test_login_page_opens(self):
        response = self.client.get(reverse("login"))
        self.assertEqual(response.status_code, 200)

    def test_dashboard_opens_after_login(self):
        User.objects.create_user("tester", password="pass12345")
        self.client.login(username="tester", password="pass12345")
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)


class ProductTests(TestCase):
    """TC-04 to TC-07: product add, price rule, delete rule."""

    def setUp(self):
        User.objects.create_user("tester", password="pass12345")
        self.client.login(username="tester", password="pass12345")
        self.category = Category.objects.create(name="Grocery")

    def test_add_product(self):
        response = self.client.post(reverse("product_add"), {
            "name": "Milk", "category": self.category.pk,
            "price": "55.00", "stock": 20,
        })
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Product.objects.filter(name="Milk").exists())

    def test_zero_price_is_rejected(self):
        self.client.post(reverse("product_add"), {
            "name": "Free Item", "category": self.category.pk,
            "price": "0", "stock": 5,
        })
        self.assertFalse(Product.objects.filter(name="Free Item").exists())

    def test_sold_product_cannot_be_deleted(self):
        product = make_product()
        customer = Customer.objects.create(name="Asha", email="a@x.com", city="Indore")
        order = Order.objects.create(customer=customer)
        OrderItem.objects.create(
            order=order, product=product, quantity=2, unit_price=product.price
        )
        self.client.post(reverse("product_delete", args=[product.pk]))
        self.assertTrue(Product.objects.filter(pk=product.pk).exists())

    def test_unsold_product_can_be_deleted(self):
        product = make_product(name="Unsold")
        self.client.post(reverse("product_delete", args=[product.pk]))
        self.assertFalse(Product.objects.filter(pk=product.pk).exists())


class SubtotalTests(TestCase):
    """TC-08: subtotal = quantity x unit price."""

    def test_subtotal(self):
        product = make_product()
        customer = Customer.objects.create(name="Ravi", email="r@x.com", city="Bhopal")
        order = Order.objects.create(customer=customer)
        item = OrderItem.objects.create(
            order=order, product=product, quantity=3, unit_price=Decimal("40.00")
        )
        self.assertEqual(item.subtotal(), Decimal("120.00"))


class AprioriTests(TestCase):
    """TC-09: Apriori finds a pattern that was planted in the data."""

    def test_finds_bread_butter_pair(self):
        baskets = (
            [{"Bread", "Butter"}] * 6
            + [{"Milk"}] * 2
            + [{"Eggs", "Bread"}] * 2
        )
        result = run_apriori(baskets, min_support=0.2, min_confidence=0.3, min_lift=1.0)
        self.assertTrue(result)
        self.assertIn("Butter", str(result))