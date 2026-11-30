import os
from infrastructure.auth import create_staff_user, init_auth_db

def main():
    nombre = os.getenv("MEDISYNC_ADMIN_NAME")
    email = os.getenv("MEDISYNC_ADMIN_EMAIL")
    password = os.getenv("MEDISYNC_ADMIN_PASSWORD")
    if not all((nombre, email, password)):
        raise SystemExit(
            "Define MEDISYNC_ADMIN_NAME, MEDISYNC_ADMIN_EMAIL y MEDISYNC_ADMIN_PASSWORD "
            "antes de ejecutar este comando."
        )
    init_auth_db()
    user = create_staff_user(nombre, email, password, "ADMIN")
    print(f"Administrador creado: {user['email']} (ID {user['id']})")

if __name__ == "__main__":
    main()
