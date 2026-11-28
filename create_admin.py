
from getpass import getpass
from auth import create_user

print("===== CREATE ADMIN ACCOUNT =====")

username = input("Enter admin username: ").strip()
password = getpass("Enter admin password: ")
confirm = getpass("Confirm admin password: ")

if not username or len(password) < 10:
    print("Username is required and password must be at least 10 characters.")
elif password != confirm:
    print("Passwords do not match.")
else:
    if create_user(username, password, "admin"):
        print("Admin account created successfully!")
    else:
        print("This username already exists.")
