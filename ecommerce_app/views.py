from django.shortcuts import render
from django.views import View
from django.views.decorators.csrf import csrf_protect
from django.utils.decorators import method_decorator
from django.db import IntegrityError, DatabaseError
from django.contrib import messages
from django.shortcuts import redirect
from .models import Contact, Product, Cart, Order
from django.contrib.auth import authenticate, login,logout
from django.contrib.auth.models import User
import re
from django.conf import settings
from django.core.mail import send_mail
import random
from django.utils.timezone import now
from datetime import timedelta
import razorpay

# Home Page
def home(request):
    return render(request, 'home.html')

# Contact Page (Class-Based View)
@method_decorator(csrf_protect, name='dispatch')
class ContactView(View):
    template_name = 'contact.html'

    def get(self, request):
        return render(request, self.template_name)

    def post(self, request):
        try:
            name = request.POST.get('name', '').strip()
            contact_num = request.POST.get('contact', '').strip()
            email = request.POST.get('email', '').strip()
            description = request.POST.get('description', '').strip()

            errors = []
            if not name:
                errors.append('Name is required.')
            if not contact_num.isdigit() or len(contact_num) < 10:
                errors.append('Enter a valid contact number (at least 10 digits).')
            if '@' not in email or '.' not in email:
                errors.append('Enter a valid email address.')
            if not description:
                errors.append('Description cannot be empty.')

            if errors:
                for error in errors:
                    messages.error(request, error)
                return render(request, self.template_name)

            Contact.objects.create(
                name=name,
                contact=contact_num,
                email=email,
                description=description
            )

            messages.success(request, 'Your message has been sent successfully!')
            return redirect('contact')

        except IntegrityError:
            messages.error(request, "Database error: A duplicate entry might exist.")
        except DatabaseError:
            messages.error(request, 'Database error: Please try again later.')
        except Exception as e:
            messages.error(request, f"An unexpected error occurred: {str(e)}")

        return render(request, self.template_name)

# Register View
def register(request):
    if request.method == "POST":
        try:
            uname = request.POST.get("uname")
            uemail = request.POST.get("uemail")
            upass = request.POST.get("upass")
            ucpass = request.POST.get("ucpass")

            if not uname or not uemail or not upass or not ucpass:
                messages.error(request, "All fields are required.")
                return redirect("register")

            if upass != ucpass:
                messages.error(request, "Passwords do not match.")
                return redirect("register")

            if len(upass) < 6:
                messages.error(request, "Password must be at least 6 characters long.")
                return redirect("register")

            if not re.search(r'[A-Za-z]', upass) or not re.search(r'[0-9]', upass):
                messages.error(request, "Password must contain both letters and numbers.")
                return redirect("register")

            if User.objects.filter(username=uname).exists():
                messages.error(request, "Username already taken.")
                return redirect("register")

            if User.objects.filter(email=uemail).exists():
                messages.error(request, "Email already registered.")
                return redirect("register")

            user = User.objects.create_user(username=uname, email=uemail, password=upass)
            user.save()

            subject = "Welcome to Shopping Kart!"
            welcome_message = f"""
Hi {uname},

Welcome to Shopping Kart – we're thrilled to have you here! 🛍️

Whether you're looking for the latest trends, best deals, or everyday essentials, we’ve got something just for you.

Here’s what you can look forward to:
- ✔️ Easy & secure shopping experience
- 🚚 Fast delivery across India
- 💬 24/7 customer support
- 🎁 Special discounts and exclusive offers

Happy shopping!  
– The Shopping Kart Team
"""
            send_mail(subject, welcome_message, settings.EMAIL_HOST_USER, [uemail], fail_silently=False)

            messages.success(request, "Registration successful! Please log in.")
            return redirect("login")

        except IntegrityError:
            messages.error(request, "Database error. Please try again.")
        except Exception as e:
            messages.error(request, f"An unexpected error occurred: {str(e)}")

    return render(request, "register.html")

# Login View
def user_login(request):
    if request.method == "POST":
        uname = request.POST.get('uname').strip()
        upass = request.POST.get('upass').strip()

        user = authenticate(username=uname, password=upass)
        if user:
            login(request, user)
            messages.success(request, "Login successful!")
            return redirect("home")
        else:
            messages.error(request, "Invalid credentials! Please try again.")
            return redirect("login")

    return render(request, "login.html")

# Logout View
def user_logout(request):
    logout(request)
    messages.success(request, "You have been logged out successfully.")
    return redirect("login")

# Forgot Password View
def forgot_password(request):
    if request.method == "POST":
        email = request.POST.get("email")

        if not User.objects.filter(email=email).exists():
            messages.error(request, "No user is registered with this email.")
            return redirect("forgot_password")

        otp = random.randint(100000, 999999)
        request.session['reset_email'] = email
        request.session['reset_otp'] = str(otp)

        subject = "Your OTP for Password Reset - Shopping Kart"
        message = f"""
Hi,

You requested to reset your password on Shopping Kart.

👉 Your OTP is: {otp}

Please enter this OTP on the website to verify your identity.

If you didn’t request this, you can ignore this email.

Thanks,
Shopping Kart Team
"""
        try:
            send_mail(subject, message, settings.EMAIL_HOST_USER, [email], fail_silently=False)
            messages.success(request, "✅ OTP has been sent to your email. Please check your inbox.")
            return redirect("verify_otp")
        except Exception as e:
            messages.error(request, f"Failed to send OTP: {e}")
            return redirect("forgot_password")

    return render(request, "forgot_password.html")

def verify_otp(request):
    if request.method == "POST":
        entered_otp = request.POST.get("otp")
        session_otp = str(request.session.get("reset_otp"))
        email = request.session.get("reset_email")

        if entered_otp == session_otp:
            messages.success(request, "✅ OTP Verified! You can now reset your password.")
            return redirect("reset_password")
        else:
            messages.error(request, "❌ Invalid OTP. Please try again.")
            return redirect("verify_otp")

    return render(request, "verify_otp.html")

def reset_password(request):
    if request.method == "POST":
        email = request.session.get("reset_email")
        new_password = request.POST.get("password")
        confirm_password = request.POST.get("confirm_password")

        if new_password != confirm_password:
            messages.error(request, "Passwords do not match!")
            return redirect("reset_password")

        if len(new_password) < 6 or not any(char.isdigit() for char in new_password) or not any(char.isalpha() for char in new_password):
            messages.error(request, "Password must be at least 6 characters long and contain both letters and numbers.")
            return redirect("reset_password")

        try:
            user = User.objects.get(email=email)
            user.set_password(new_password)
            user.save()

            messages.success(request, "Password reset successful! You can log in now.")
            return redirect("login")

        except User.DoesNotExist:
            messages.error(request, "No account found with this email address.")

    return render(request, "reset_password.html")

# Contact (function-based)
def contact(request):
    return render(request, 'contact.html')

def product(request):
    p = Product.objects.filter(is_active=True)
    print(p)  # Check if the queryset is returning products
    context = {'data': p}
    return render(request, "product.html", context)

# Product List View
def product_detail(request,pid):
    p=Product.objects.filter(id=pid)
    # print(p)
    context = {'data': p}
    return render(request,'product_details.html',context)

from django.db.models import Q

def catfilter(request, cv):
    q1 = Q(category=cv)
    q2 = Q(is_active=True)
    p = Product.objects.filter(q1 & q2)

    context = {'data': p}
    return render(request,'product.html',context)

def sortfilter(request, sv):
    context={}

    if sv=='1':
        t=('-price')
    else:
        t=('price')
    p = Product.objects.order_by(t).filter(is_active=True)
    context = {'data': p}
    return render(request,'product.html',context)

def pricefilter(request):
    mn=request.GET['min']
    mx=request.GET['max']

    q1 = Q(price__get=mn)
    q2 = Q(price__let=mx)
    q3 = Q(is_active=True)

    p = Product.objects.filter(q1 & q2&q3)
    context = {'data': p}
    return render(request,'product.html',context)

def srcfilter(request):
    s = request.GET.get('search', '').strip()
    pname=Product.objects.filter(name__icontains=s)
    pdet=Product.objects.filter(pdetails__icontains=s)
    alldata=pname.union(pdet)
    #print(alldata)
    context={}
    if alldata.count()==0:
        context['errmsg']='product not found'

    context['data'] = alldata
    return render(request,'product.html',context)

def add_to_cart(request, pid):
    if request.user.is_authenticated:
        user = request.user
        product = Product.objects.get(id=pid)
        cart_item, created = Cart.objects.get_or_create(uid=user, pid=product)


        if not created:
            messages.info(request, "Item already in cart.")
        else:
            messages.success(request, "Item added to cart successfully.")
        return redirect('cart')
    return redirect('login')

def cart(request):
    user_cart = Cart.objects.filter(uid=request.user)
    total_price = sum(item.pid.price * item.qty for item in user_cart)

    return render(request, 'cart.html', {'data': user_cart, 'total_price': total_price,'n': len(user_cart)})

def updateqty(request, x, cid):
    c = Cart.objects.filter(id=cid)
    q =c[0].qty
    if x=='1':
        q+=1
    elif q>1:
        q-=1
    
    c.update(qty=q)
    return redirect('cart')


def remove(request,cid):
    c=Cart.object.filter(id=cid)
    c.delete()
    return redirect('/cart')

def placeorder(request):
    c = Cart.objects.filter(uid=request.user)
    for i in c:
        a = i.pid.price*i.qty
        o=Order.objects.create(
            uid=i.uid,
            pid=i.pid,
            qty=i.qty,
            amt=a
        )
        o.save()
        i.delete()
    return redirect('fetchorder')

def fetchorder(request):
    o=Order.objects.filter(uid=request.user)
    context={}
    s=0
    for i in o:
        s+=i.amt
    context['data']=o
    context['total_amount'] = s
    context['n']=len(o)
    return render(request, 'placeorder.html', context)


def makepayment(request):
    client = razorpay.Client(auth=("rzp_test_0cZOKkv2JT3kMN", "2JknC0N7GWmm1I9Lj4R908AB"))
    total_amount = sum(order.amt for order in Order.objects.filter(uid=request.user.id))
    
    payment = client.order.create({"amount": total_amount * 100, "currency": "INR", "receipt": "order_rcptid_11"})
    return render(request, "pay.html", {"payment": payment})

def paymentsuccess(request):
    total_amount = sum(order.amt for order in Order.objects.filter(uid=request.user.id))
    return render(request, "paymentsuccess.html", {"total_amount": total_amount})
    




