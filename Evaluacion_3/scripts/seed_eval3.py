import os
from pymongo import MongoClient

MONGO_URL = os.getenv("MONGO_URL", "mongodb://mongodb:27017/")
client = MongoClient(MONGO_URL, serverSelectionTimeoutMS=5000)
db = client["UNAB"]

db["pedidos"].delete_many({})
db["pagos"].delete_many({})
db["productos"].delete_many({})
db["clientes"].delete_many({"user_id": {"$in": ["CLI-0001", "CLI-0002"]}})

productos_iniciales = [
    {
        "nombre": "Completo Italiano",
        "descripcion": "Salchicha, palta, tomate y mayonesa casera",
        "precio": 3500,
        "stock": 50,
        "disponible": True,
    },
    {
        "nombre": "Hot Dog Texano",
        "descripcion": "Salchicha americana, tocino, queso cheddar y cebolla crispy",
        "precio": 4500,
        "stock": 40,
        "disponible": True,
    },
    {
        "nombre": "Papas Cheddar",
        "descripcion": "Papas fritas con salsa cheddar y ciboulette",
        "precio": 3200,
        "stock": 30,
        "disponible": True,
    },
    {
        "nombre": "Doggy Clásico",
        "descripcion": "Salchicha, tomate, palta y mayonesa",
        "precio": 4990,
        "stock": 45,
        "disponible": True,
    },
    {
        "nombre": "Doggy Americano",
        "descripcion": "Salchicha, cheddar, cebolla crispy y salsa especial",
        "precio": 5490,
        "stock": 35,
        "disponible": True,
    },
    {
        "nombre": "Papas Doggy's",
        "descripcion": "Papas fritas crujientes con salsa a elección",
        "precio": 3490,
        "stock": 40,
        "disponible": True,
    },
    {
        "nombre": "Box para compartir",
        "descripcion": "Papas, chicken bites y salsas para compartir",
        "precio": 8990,
        "stock": 25,
        "disponible": True,
    },
    {
        "nombre": "Chicken Wrap",
        "descripcion": "Pollo crispy, lechuga, tomate y salsa Doggy's",
        "precio": 5990,
        "stock": 30,
        "disponible": True,
    },
    {
        "nombre": "Sundae Doggy's",
        "descripcion": "Helado cremoso con salsa de chocolate o frutilla",
        "precio": 2990,
        "stock": 35,
        "disponible": True,
    },
    {
        "nombre": "Chicken Burger",
        "descripcion": "Pollo crispy, queso cheddar, lechuga y salsa especial",
        "precio": 6490,
        "stock": 30,
        "disponible": True,
    },
    {
        "nombre": "Súper Doggonazo 2x1",
        "descripcion": "Promoción del mes: 2x1 en Super Doggonazo",
        "precio": 5990,
        "stock": 30,
        "disponible": True,
    },
    {
        "nombre": "Snackbox para la mesa",
        "descripcion": "Promoción del mes: Snackbox para compartir",
        "precio": 7990,
        "stock": 25,
        "disponible": True,
    },
    {
        "nombre": "Huracán de regalo",
        "descripcion": "Promoción del mes: Huracán de regalo",
        "precio": 0,
        "stock": 30,
        "disponible": True,
    },
    {
        "nombre": "Combo Doggonazo (Sin Stock)",
        "descripcion": "Producto de prueba para validar rechazo por stock/disponibilidad",
        "precio": 5990,
        "stock": 0,
        "disponible": False,
    },
]

db["productos"].insert_many(productos_iniciales)

clientes_iniciales = [
    {
        "user_id": "CLI-0001",
        "nombre": "Cliente Demo Uno",
        "email": "cliente1.demo@doggys.test",
        "telefono": "+56911111111",
        "direccion": "Av. Pajaritos 1234, Maipu",
    },
    {
        "user_id": "CLI-0002",
        "nombre": "Cliente Demo Dos",
        "email": "cliente2.demo@doggys.test",
        "telefono": "+56922222222",
        "direccion": "Av. 5 de Abril 567, Maipu",
    },
]

db["clientes"].insert_many(clientes_iniciales)

print(
    f"[SEED OK] productos={db['productos'].count_documents({})}, "
    f"clientes={db['clientes'].count_documents({})}, "
    f"pedidos={db['pedidos'].count_documents({})}, "
    f"pagos={db['pagos'].count_documents({})}"
)