import sqlite3
import hashlib
import os

print("=== GEF INVENTORY: ADMIN PASSWORD RESET TOOL ===")
print("Warning: Only use this if you have forgotten your password.\n")

if not os.path.exists("gef_inventory.db"):
    print("Error: Database 'gef_inventory.db' not found. Please run the server first.")
    input("Press Enter to exit...")
    exit()

new_password = input("Enter your new Admin Password: ").strip()

if not new_password:
    print("Error: Password cannot be blank.")
else:
    # Encrypt the new password
    hashed = hashlib.sha256(new_password.encode()).hexdigest()

    try:
        conn = sqlite3.connect("gef_inventory.db")
        cursor = conn.cursor()
        
        # Check if admin user exists, if not, create it
        cursor.execute("SELECT COUNT(*) FROM admin_users WHERE username = 'admin'")
        if cursor.fetchone()[0] == 0:
            cursor.execute("INSERT INTO admin_users (username, password_hash) VALUES (?, ?)", ("admin", hashed))
        else:
            cursor.execute("UPDATE admin_users SET password_hash = ? WHERE username = 'admin'", (hashed,))
            
        conn.commit()
        conn.close()
        print("\n✅ Password successfully reset!")
        print("You can now log in to the Dashboard with your new password.")
    except Exception as e:
        print(f"\n❌ Failed to update database: {e}")

input("\nPress Enter to close this window...")