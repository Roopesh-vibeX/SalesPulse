import random
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from dashboard.models import Category, Product, Customer, Order, OrderItem

PRODUCTS = {
    "Groceries": [("Bread", 40), ("Butter", 58), ("Milk 1L", 64), ("Eggs (12)", 90),
                  ("Cheese Slices", 120), ("Rice 5kg", 380)],
    "Snacks": [("Chips", 20), ("Cold Drink", 45), ("Biscuits", 30),
               ("Namkeen", 55), ("Chocolate", 50)],
    "Personal Care": [("Shampoo", 180), ("Soap", 35), ("Toothpaste", 95), ("Face Wash", 150)],
    "Electronics": [("Earphones", 499), ("USB Cable", 199), ("Power Bank", 999), ("Phone Case", 299)],
}

# Items that are often bought together (gives Apriori real patterns later)
COMBOS = [
    ("Bread", "Butter"), ("Bread", "Eggs (12)"), ("Chips", "Cold Drink"),
    ("Shampoo", "Soap"), ("Toothpaste", "Face Wash"), ("Earphones", "Phone Case"),
    ("Power Bank", "USB Cable"), ("Milk 1L", "Biscuits"),
]

CITIES = ["Indore", "Bhopal", "Ujjain", "Dewas", "Ratlam", "Jabalpur", "Gwalior"]
FIRST = ["Aarav", "Riya", "Kabir", "Ananya", "Vivaan", "Isha", "Rohan", "Meera",
         "Aditya", "Sneha", "Arjun", "Pooja", "Karan", "Nisha", "Yash", "Tanvi"]
LAST = ["Sharma", "Verma", "Patel", "Jain", "Gupta", "Mehta", "Singh", "Joshi", "Chouhan", "Yadav"]


class Command(BaseCommand):
    help = "Fill the database with realistic demo sales data"

    def handle(self, *args, **options):
        # start clean so you can run this command again any time
        OrderItem.objects.all().delete()
        Order.objects.all().delete()
        Customer.objects.all().delete()
        Product.objects.all().delete()
        Category.objects.all().delete()

        products = {}
        for cat_name, items in PRODUCTS.items():
            cat = Category.objects.create(name=cat_name)
            for name, price in items:
                products[name] = Product.objects.create(
                    name=name, category=cat, price=price, stock=random.randint(20, 200)
                )

        customers = [
            Customer.objects.create(
                name=f"{random.choice(FIRST)} {random.choice(LAST)}",
                email=f"customer{i}@example.com",
                city=random.choice(CITIES),
            )
            for i in range(60)
        ]

        now = timezone.now()
        names = list(products.keys())

        for _ in range(600):
            order = Order.objects.create(
                customer=random.choice(customers),
                order_date=now - timedelta(days=random.randint(0, 180),
                                           hours=random.randint(0, 23)),
            )

            if random.random() < 0.6:
                basket = set(random.choice(COMBOS))
                basket.update(random.sample(names, random.randint(0, 2)))
            else:
                basket = set(random.sample(names, random.randint(1, 3)))

            OrderItem.objects.bulk_create([
                OrderItem(order=order, product=products[n],
                          quantity=random.randint(1, 3), unit_price=products[n].price)
                for n in basket
            ])

        self.stdout.write(self.style.SUCCESS("Done: 60 customers, 600 orders created."))