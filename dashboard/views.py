from collections import defaultdict
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, DecimalField, ExpressionWrapper, F, Q, Sum
from django.db.models.functions import TruncMonth
from django.shortcuts import get_object_or_404, redirect, render

from django.db import transaction
from .forms import CustomerForm, ProductForm
from .apriori import run_apriori
from .models import Category, Customer, Order, OrderItem, Product
from django.contrib.auth.views import LoginView
from django.core.cache import cache

class LimitedLoginView(LoginView):
    """Blocks a username+IP for 5 minutes after 5 wrong passwords."""
    template_name = "dashboard/login.html"
    redirect_authenticated_user = True
    MAX_TRIES = 5
    LOCK_SECONDS = 300

    def _key(self, request):
        user = request.POST.get("username", "").lower()
        ip = request.META.get("REMOTE_ADDR", "")
        return f"login_fail_{user}_{ip}"

    def post(self, request, *args, **kwargs):
        if cache.get(self._key(request), 0) >= self.MAX_TRIES:
            form = self.get_form()
            form.add_error(None, "Too many failed attempts. Try again in 5 minutes.")
            return self.render_to_response(self.get_context_data(form=form))
        return super().post(request, *args, **kwargs)

    def form_invalid(self, form):
        key = self._key(self.request)
        cache.set(key, cache.get(key, 0) + 1, self.LOCK_SECONDS)
        return super().form_invalid(form)

    def form_valid(self, form):
        cache.delete(self._key(self.request))
        return super().form_valid(form)

def line_total(prefix=""):
    """quantity x unit_price, usable from any related table via prefix."""
    return ExpressionWrapper(
        F(f"{prefix}quantity") * F(f"{prefix}unit_price"),
        output_field=DecimalField(max_digits=12, decimal_places=2),
    )


def paginate(request, queryset, per_page=10):
    params = request.GET.copy()
    params.pop("page", None)
    page = Paginator(queryset, per_page).get_page(request.GET.get("page"))
    return page, params.urlencode()


def to_chart(rows, key, fmt=str):
    """Turn grouped query rows into {labels: [...], values: [...]} for Chart.js."""
    return {
        "labels": [fmt(r[key]) for r in rows],
        "values": [round(float(r["total"])) for r in rows],
    }


# ---------- Dashboard ----------

@login_required
def home(request):
    revenue = OrderItem.objects.aggregate(total=Sum(line_total()))["total"] or 0

    monthly = (
        OrderItem.objects
        .annotate(month=TruncMonth("order__order_date"))
        .values("month")
        .annotate(total=Sum(line_total()))
        .order_by("month")
    )

    recent_orders = (
        Order.objects.select_related("customer")
        .annotate(total=Sum(line_total("items__")))
        .order_by("-order_date")[:6]
    )
    low_stock = (
        Product.objects.select_related("category")
        .filter(stock__lt=30)
        .order_by("stock")[:6]
    )

    context = {
        "revenue": f"{revenue:,.0f}",
        "orders": Order.objects.count(),
        "customers": Customer.objects.count(),
        "products": Product.objects.count(),
        "charts": {"monthly": to_chart(monthly, "month", lambda d: d.strftime("%b %Y"))},
        "recent_orders": recent_orders,
        "low_stock": low_stock,
    }
    return render(request, "dashboard/home.html", context)


# ---------- Insights ----------

def read_percent(value, default, low, high):
    """Read a number from the URL safely and keep it inside a sensible range."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    return min(max(number, low), high)


def build_baskets():
    """One basket (a set of product names) per order."""
    baskets = defaultdict(set)
    for order_id, name in OrderItem.objects.values_list("order_id", "product__name"):
        baskets[order_id].add(name)
    return list(baskets.values())


@login_required
def insights(request):
    items = OrderItem.objects

    top_products = (items.values("product__name")
                    .annotate(total=Sum(line_total())).order_by("-total")[:5])
    categories = (items.values("product__category__name")
                  .annotate(total=Sum(line_total())).order_by("-total"))
    cities = (items.values("order__customer__city")
              .annotate(total=Sum(line_total())).order_by("-total"))

    charts = {
        "products": to_chart(top_products, "product__name"),
        "categories": to_chart(categories, "product__category__name"),
        "cities": to_chart(cities, "order__customer__city"),
    }

    # Market-basket analysis (Apriori)
    support = read_percent(request.GET.get("support"), 2.0, 0.5, 50)
    confidence = read_percent(request.GET.get("confidence"), 25.0, 5, 100)
    baskets = build_baskets()
    rules = run_apriori(baskets, support / 100, confidence / 100)[:12]

    context = {
        "charts": charts,
        "rules": rules,
        "n_orders": len(baskets),
        "support": support,
        "confidence": confidence,
    }
    return render(request, "dashboard/insights.html", context)

@login_required
def product_list(request):
    q = request.GET.get("q", "").strip()
    cat = request.GET.get("category", "")

    products = Product.objects.select_related("category").order_by("name")
    if q:
        products = products.filter(name__icontains=q)
    if cat:
        products = products.filter(category_id=cat)

    page, querystring = paginate(request, products)
    context = {"page": page, "q": q, "cat": cat,
               "categories": Category.objects.all(), "querystring": querystring}
    return render(request, "dashboard/product_list.html", context)


@login_required
def product_add(request):
    form = ProductForm(request.POST or None)
    if form.is_valid():
        form.save()
        messages.success(request, "Product added successfully.")
        return redirect("product_list")
    return render(request, "dashboard/product_form.html", {"form": form, "title": "Add Product"})


@login_required
def product_edit(request, pk):
    product = get_object_or_404(Product, pk=pk)
    form = ProductForm(request.POST or None, instance=product)
    if form.is_valid():
        form.save()
        messages.success(request, "Product updated successfully.")
        return redirect("product_list")
    return render(request, "dashboard/product_form.html", {"form": form, "title": "Edit Product"})


@login_required
def product_delete(request, pk):
    product = get_object_or_404(Product, pk=pk)

    if product.orderitem_set.exists():
        messages.error(request, f"'{product.name}' has sales history, so it cannot be deleted.")
        return redirect("product_list")

    if request.method == "POST":
        product.delete()
        messages.success(request, "Product deleted.")
        return redirect("product_list")
    return render(request, "dashboard/product_confirm_delete.html", {"product": product})


# ---------- Customers ----------

@login_required
def customer_add(request):
    form = CustomerForm(request.POST or None)
    if form.is_valid():
        form.save()
        messages.success(request, "Customer added successfully.")
        return redirect("customer_list")
    return render(request, "dashboard/customer_form.html", {"form": form, "title": "Add Customer"})


@login_required
def customer_edit(request, pk):
    customer = get_object_or_404(Customer, pk=pk)
    form = CustomerForm(request.POST or None, instance=customer)
    if form.is_valid():
        form.save()
        messages.success(request, "Customer updated successfully.")
        return redirect("customer_list")
    return render(request, "dashboard/customer_form.html", {"form": form, "title": "Edit Customer"})


@login_required
def customer_delete(request, pk):
    customer = get_object_or_404(Customer, pk=pk)
    if customer.orders.exists():
        messages.error(request, f"'{customer.name}' has orders, so cannot be deleted.")
        return redirect("customer_list")
    if request.method == "POST":
        customer.delete()
        messages.success(request, "Customer deleted.")
        return redirect("customer_list")
    return render(request, "dashboard/customer_confirm_delete.html", {"customer": customer})



@login_required
def customer_list(request):
    q = request.GET.get("q", "").strip()

    customers = Customer.objects.annotate(
        order_count=Count("orders", distinct=True),
        total_spent=Sum(line_total("orders__items__")),
    ).order_by("-total_spent", "name")

    if q:
        customers = customers.filter(
            Q(name__icontains=q) | Q(city__icontains=q) | Q(email__icontains=q)
        )

    page, querystring = paginate(request, customers)
    return render(request, "dashboard/customer_list.html",
                  {"page": page, "q": q, "querystring": querystring})


# ---------- Sales (orders) ----------

@login_required
def sale_list(request):
    q = request.GET.get("q", "").strip()

    orders = Order.objects.select_related("customer").annotate(
        item_count=Sum("items__quantity"),
        total=Sum(line_total("items__")),
    ).order_by("-order_date")

    if q:
        condition = Q(customer__name__icontains=q)
        if q.isdigit():
            condition |= Q(pk=int(q))
        orders = orders.filter(condition)

    page, querystring = paginate(request, orders)
    return render(request, "dashboard/sale_list.html",
                  {"page": page, "q": q, "querystring": querystring})


@login_required
def sale_detail(request, pk):
    order = get_object_or_404(Order.objects.select_related("customer"), pk=pk)
    items = order.items.select_related("product")
    total = sum(item.subtotal() for item in items)
    return render(request, "dashboard/sale_detail.html",
                  {"order": order, "items": items, "total": total})


# ---------- New Sale (billing) ----------

@login_required
def sale_add(request):
    customers = Customer.objects.order_by("name")
    products = Product.objects.select_related("category").order_by("name")
    error = None
    chosen_customer = ""
    chosen_rows = []

    if request.method == "POST":
        chosen_customer = request.POST.get("customer", "")
        pids = request.POST.getlist("product")
        qtys = request.POST.getlist("quantity")
        chosen_rows = list(zip(pids, qtys))

        # merge duplicate products into one line
        wanted = {}
        try:
            for pid, qty in chosen_rows:
                if not pid:
                    continue
                qty = int(qty)
                if qty < 1:
                    raise ValueError
                wanted[int(pid)] = wanted.get(int(pid), 0) + qty
            customer = Customer.objects.get(pk=int(chosen_customer))
        except (ValueError, Customer.DoesNotExist):
            customer = None
            error = "Choose a customer and enter a whole-number quantity of 1 or more."

        if not error and not wanted:
            error = "Add at least one product to the bill."

        if not error:
            with transaction.atomic():
                locked = {p.pk: p for p in
                          Product.objects.select_for_update().filter(pk__in=wanted)}
                if len(locked) != len(wanted):
                    error = "One of the products no longer exists."
                else:
                    for pid, qty in wanted.items():
                        if qty > locked[pid].stock:
                            error = (f"Not enough stock for '{locked[pid].name}': "
                                     f"{locked[pid].stock} left, {qty} requested.")
                            break
                if not error:
                    order = Order.objects.create(customer=customer)
                    for pid, qty in wanted.items():
                        p = locked[pid]
                        OrderItem.objects.create(order=order, product=p,
                                                 quantity=qty, unit_price=p.price)
                        p.stock -= qty
                        p.save(update_fields=["stock"])
                    messages.success(request, f"Sale #{order.pk} saved. Stock updated.")
                    return redirect("sale_detail", pk=order.pk)

    context = {"customers": customers, "products": products, "error": error,
               "chosen_customer": chosen_customer,
               "chosen_rows": chosen_rows or [("", "1")]}
    return render(request, "dashboard/sale_form.html", context)
