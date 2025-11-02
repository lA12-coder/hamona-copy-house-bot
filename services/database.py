import aiosqlite
import os
from typing import List, Optional, Dict, Any
from models.order import Order, OrderStatus, FulfillmentType
from models.service import Service
from models.product import Product
import logging

class DatabaseManager:
    def __init__(self, db_path: str):
        # Allow override via argument or environment variable
        self.db_path = db_path or os.getenv("DATABASE_PATH", "astu_bot.db")
        # persistent connection (created in initialize)
        self._conn: aiosqlite.Connection | None = None

    async def initialize(self):
        """Initialize database tables and open persistent connection"""
        # Open a persistent connection for the lifetime of the bot
        self._conn = await aiosqlite.connect(self.db_path)
        # Use sqlite Row factory for convenience when fetching
        self._conn.row_factory = aiosqlite.Row

        db = self._conn

        # Create orders table
        await db.execute('''
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                username TEXT,
                service_name TEXT,
                fulfillment TEXT,
                delivery_time TEXT,
                delivery_address TEXT,
                status TEXT NOT NULL,
                payment_photo_file_id TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')

        # Create order_items table for product orders
        await db.execute('''
            CREATE TABLE IF NOT EXISTS order_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id INTEGER NOT NULL,
                product_id INTEGER NOT NULL,
                quantity INTEGER NOT NULL,
                price_per_unit REAL NOT NULL,
                FOREIGN KEY (order_id) REFERENCES orders (id),
                FOREIGN KEY (product_id) REFERENCES products (id)
            )
        ''')

        # Create products table
        await db.execute('''
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                price REAL NOT NULL,
                stock INTEGER NOT NULL DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')

        # Create services table
        await db.execute('''
            CREATE TABLE IF NOT EXISTS services (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE NOT NULL,
                available BOOLEAN NOT NULL DEFAULT 1,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')

        # Create store_state table
        await db.execute('''
            CREATE TABLE IF NOT EXISTS store_state (
                id INTEGER PRIMARY KEY DEFAULT 1,
                is_open BOOLEAN NOT NULL DEFAULT 1,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')

        # Insert default store state if not exists
        await db.execute('''
            INSERT OR IGNORE INTO store_state (id, is_open) VALUES (1, 1)
        ''')

        await db.commit()
    
    async def create_order(self, order_data: Dict[str, Any]) -> Order:
        """Create a new order"""
        db = self._conn or await aiosqlite.connect(self.db_path)
        cursor = await db.execute('''
            INSERT INTO orders (user_id, username, service_name, fulfillment,delivery_time, delivery_address, status)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (
            order_data['user_id'],
            order_data.get('username'),
            order_data.get('service_name'),
            order_data.get('fulfillment'),
            order_data.get('delivery_time'),
            order_data.get('delivery_address'),
            order_data['status']
        ))

        order_id = cursor.lastrowid

        # Add order items if any
        if 'product_items' in order_data and order_data['product_items']:
            for product_id, quantity in order_data['product_items']:
                product = await self.get_product(product_id)
                if product:
                    await db.execute('''
                        INSERT INTO order_items (order_id, product_id, quantity, price_per_unit)
                        VALUES (?, ?, ?, ?)
                    ''', (order_id, product_id, quantity, product.price))

        if self._conn:
            await self._conn.commit()
        else:
            await db.commit()

        if order_id is None:
            raise ValueError("order_id is None after order creation.")
        order = await self.get_order(order_id)
        if order is None:
            raise ValueError(f"Order with id {order_id} could not be created or found.")
        return order
    
    async def get_order(self, order_id: int) -> Optional[Order]:
        """Get order by ID"""
        db = self._conn or await aiosqlite.connect(self.db_path)
        # ensure row_factory
        db.row_factory = aiosqlite.Row

        cursor = await db.execute('''
            SELECT * FROM orders WHERE id = ?
        ''', (order_id,))

        row = await cursor.fetchone()
        if not row:
            return None

        # Get order items
        cursor = await db.execute('''
            SELECT oi.*, p.name as product_name 
            FROM order_items oi 
            JOIN products p ON oi.product_id = p.id 
            WHERE oi.order_id = ?
        ''', (order_id,))

        items = await cursor.fetchall()
        product_items = [(item['product_name'], item['quantity']) for item in items]

        return Order(
            order_id=row['id'],
            user_id=row['user_id'],
            username=row['username'],
            service_name=row['service_name'],
            fulfillment=FulfillmentType[row['fulfillment']] if row['fulfillment'] else None,
            delivery_time=row['delivery_time'],
            delivery_address=row['delivery_address'],
            status=OrderStatus[row['status']],
            payment_photo_file_id=row['payment_photo_file_id'],
            product_items=product_items
        )
    
    async def list_orders(self, limit: int = 50) -> List[Order]:
        """List all orders"""
        db = self._conn or await aiosqlite.connect(self.db_path)
        db.row_factory = aiosqlite.Row

        cursor = await db.execute('''
            SELECT * FROM orders ORDER BY created_at DESC LIMIT ?
        ''', (limit,))

        rows = await cursor.fetchall()
        orders = []

        for row in rows:
            order = await self.get_order(row['id'])
            if order:
                orders.append(order)

        return orders
    
    async def update_order_status(self, order_id: int, status: OrderStatus) -> bool:
        """Update order status"""
        db = self._conn or await aiosqlite.connect(self.db_path)
        cursor = await db.execute('''
            UPDATE orders SET status = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
        ''', (status.name, order_id))

        if self._conn:
            await self._conn.commit()
        else:
            await db.commit()

        return cursor.rowcount > 0
    
    async def update_payment_photo(self, order_id: int, photo_file_id: str) -> bool:
        """Update payment photo for order"""
        db = self._conn or await aiosqlite.connect(self.db_path)
        cursor = await db.execute('''
            UPDATE orders SET payment_photo_file_id = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
        ''', (photo_file_id, order_id))

        if self._conn:
            await self._conn.commit()
        else:
            await db.commit()

        return cursor.rowcount > 0
    
    async def create_product(self, product: Product) -> Product:
        """Create a new product"""
        db = self._conn or await aiosqlite.connect(self.db_path)
        cursor = await db.execute('''
            INSERT INTO products (name, price, stock)
            VALUES (?, ?, ?)
        ''', (product.name, product.price, product.stock))

        if cursor.lastrowid is None:
            raise ValueError("Failed to retrieve lastrowid for product creation.")
        product.id = int(cursor.lastrowid)
        if self._conn:
            await self._conn.commit()
        else:
            await db.commit()

        return product
    
    async def get_product(self, product_id: int) -> Optional[Product]:
        """Get product by ID"""
        db = self._conn or await aiosqlite.connect(self.db_path)
        db.row_factory = aiosqlite.Row

        cursor = await db.execute('''
            SELECT * FROM products WHERE id = ?
        ''', (product_id,))

        row = await cursor.fetchone()
        if not row:
            return None

        return Product(
            id=row['id'],
            name=row['name'],
            price=row['price'],
            stock=row['stock']
        )
    
    async def list_products(self) -> List[Product]:
        """List all products"""
        db = self._conn or await aiosqlite.connect(self.db_path)
        db.row_factory = aiosqlite.Row

        cursor = await db.execute('''
            SELECT * FROM products ORDER BY name
        ''')

        rows = await cursor.fetchall()
        return [
            Product(
                id=row['id'],
                name=row['name'],
                price=row['price'],
                stock=row['stock']
            )
            for row in rows
        ]

    async def get_product_by_name(self, name: str) -> Optional[Product]:
        """Fetch a single product by case-insensitive name match."""
        db = self._conn or await aiosqlite.connect(self.db_path)
        db.row_factory = aiosqlite.Row

        cursor = await db.execute(
            '''
            SELECT * FROM products
            WHERE LOWER(name) = LOWER(?)
            ORDER BY id
            LIMIT 1
            ''',
            (name,),
        )

        row = await cursor.fetchone()
        if not row:
            return None

        return Product(
            id=row['id'],
            name=row['name'],
            price=row['price'],
            stock=row['stock'],
        )

    async def update_product_fields(self, product_id: int, *, price: Optional[float] = None, stock: Optional[int] = None) -> bool:
        """Update selected product fields while refreshing the timestamp."""
        updates: List[str] = []
        params: List[Any] = []

        if price is not None:
            updates.append("price = ?")
            params.append(price)
        if stock is not None:
            updates.append("stock = ?")
            params.append(stock)

        if not updates:
            return False

        updates.append("updated_at = CURRENT_TIMESTAMP")
        sql = f"UPDATE products SET {', '.join(updates)} WHERE id = ?"
        params.append(product_id)

        db = self._conn or await aiosqlite.connect(self.db_path)
        cursor = await db.execute(sql, params)

        if self._conn:
            await self._conn.commit()
        else:
            await db.commit()

        return cursor.rowcount > 0

    async def remove_duplicate_products(self) -> int:
        """Remove duplicate product entries keeping the earliest record per name."""
        db = self._conn or await aiosqlite.connect(self.db_path)
        db.row_factory = aiosqlite.Row

        cursor = await db.execute(
            '''
            SELECT id, name
            FROM products
            ORDER BY LOWER(name), id
            '''
        )

        rows = await cursor.fetchall()
        seen = {}
        duplicates: List[int] = []
        for row in rows:
            key = (row['name'] or '').strip().lower()
            if key in seen:
                duplicates.append(row['id'])
            else:
                seen[key] = row['id']

        if not duplicates:
            return 0

        placeholders = ','.join('?' for _ in duplicates)
        await db.execute(f"DELETE FROM products WHERE id IN ({placeholders})", duplicates)

        if self._conn:
            await self._conn.commit()
        else:
            await db.commit()

        return len(duplicates)
    
    async def update_product_stock(self, product_id: int, new_stock: int) -> bool:
        """Update product stock"""
        db = self._conn or await aiosqlite.connect(self.db_path)
        cursor = await db.execute('''
            UPDATE products SET stock = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
        ''', (new_stock, product_id))

        if self._conn:
            await self._conn.commit()
        else:
            await db.commit()

        return cursor.rowcount > 0
    
    async def create_service(self, service: Service) -> Service:
        """Create a new service"""
        db = self._conn or await aiosqlite.connect(self.db_path)
        await db.execute('''
            INSERT OR REPLACE INTO services (name, available)
            VALUES (?, ?)
        ''', (service.name, service.available))

        if self._conn:
            await self._conn.commit()
        else:
            await db.commit()

        return service
    
    async def get_service(self, service_name: str) -> Optional[Service]:
        """Get service by name"""
        db = self._conn or await aiosqlite.connect(self.db_path)
        db.row_factory = aiosqlite.Row

        cursor = await db.execute('''
            SELECT * FROM services WHERE name = ?
        ''', (service_name,))

        row = await cursor.fetchone()
        if not row:
            return None

        return Service(
            name=row['name'],
            available=bool(row['available'])
        )
    
    async def list_services(self) -> List[Service]:
        """List all services"""
        db = self._conn or await aiosqlite.connect(self.db_path)
        db.row_factory = aiosqlite.Row

        cursor = await db.execute('''
            SELECT * FROM services ORDER BY name
        ''')

        rows = await cursor.fetchall()
        return [
            Service(
                name=row['name'],
                available=bool(row['available'])
            )
            for row in rows
        ]
    
    async def update_service_availability(self, service_name: str, available: bool) -> bool:
        """Update service availability"""
        db = self._conn or await aiosqlite.connect(self.db_path)
        cursor = await db.execute('''
            UPDATE services SET available = ?, updated_at = CURRENT_TIMESTAMP
            WHERE name = ?
        ''', (available, service_name))

        if self._conn:
            await self._conn.commit()
        else:
            await db.commit()

        return cursor.rowcount > 0
    
    async def get_store_state(self) -> bool:
        """Get store open/closed state"""
        db = self._conn or await aiosqlite.connect(self.db_path)
        db.row_factory = aiosqlite.Row

        cursor = await db.execute('''
            SELECT is_open FROM store_state WHERE id = 1
        ''')

        row = await cursor.fetchone()
        return bool(row['is_open']) if row else True
    
    async def set_store_state(self, is_open: bool) -> bool:
        """Set store open/closed state"""
        db = self._conn or await aiosqlite.connect(self.db_path)
        cursor = await db.execute('''
            UPDATE store_state SET is_open = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = 1
        ''', (is_open,))

        if self._conn:
            await self._conn.commit()
        else:
            await db.commit()

        return cursor.rowcount > 0
    
    async def get_orders_by_user(self, user_id: str) -> List[Order]:
        """Get orders by user ID"""
        db = self._conn or await aiosqlite.connect(self.db_path)
        db.row_factory = aiosqlite.Row

        cursor = await db.execute('''
            SELECT * FROM orders WHERE user_id = ? ORDER BY created_at DESC
        ''', (user_id,))

        rows = await cursor.fetchall()
        orders = []

        for row in rows:
            order = await self.get_order(row['id'])
            if order:
                orders.append(order)

        return orders
    
    async def get_orders_by_status(self, status: OrderStatus) -> List[Order]:
        """Get orders by status"""
        db = self._conn or await aiosqlite.connect(self.db_path)
        db.row_factory = aiosqlite.Row

        cursor = await db.execute('''
            SELECT * FROM orders WHERE status = ? ORDER BY created_at DESC
        ''', (status.name,))

        rows = await cursor.fetchall()
        orders = []

        for row in rows:
            order = await self.get_order(row['id'])
            if order:
                orders.append(order)

        return orders

    async def delete_product_by_name(self, product_name: str) -> bool:
        """Delete product by name. Returns True if deleted, False if not found."""
        db = self._conn or await aiosqlite.connect(self.db_path)
        cursor = await db.execute('''
            DELETE FROM products WHERE name = ?
        ''', (product_name,))

        if self._conn:
            await self._conn.commit()
        else:
            await db.commit()

        return cursor.rowcount > 0

    async def create_product_order_transaction(
        self,
        *,
        user_id: str,
        product_id: int,
        qty: int,
        status: OrderStatus,
        username: Optional[str] = None,
    ):
        """Atomically update stock and create a product order to avoid races."""
        if not self._conn:
            return await self._create_product_order_simple(
                user_id=user_id,
                product_id=product_id,
                qty=qty,
                status=status,
                username=username,
            )

        db = self._conn
        try:
            await db.execute('BEGIN IMMEDIATE')

            cursor = await db.execute('SELECT id, price, stock FROM products WHERE id = ?', (product_id,))
            row = await cursor.fetchone()
            if not row:
                await db.rollback()
                return None

            price = row['price']
            stock = row['stock']
            if stock < qty:
                await db.rollback()
                return None

            new_stock = stock - qty
            await db.execute(
                'UPDATE products SET stock = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?',
                (new_stock, product_id),
            )

            cursor = await db.execute(
                '''
                INSERT INTO orders (user_id, username, status)
                VALUES (?, ?, ?)
                ''',
                (user_id, username, status.name),
            )
            order_id = cursor.lastrowid

            await db.execute(
                '''
                INSERT INTO order_items (order_id, product_id, quantity, price_per_unit)
                VALUES (?, ?, ?, ?)
                ''',
                (order_id, product_id, qty, price),
            )

            await db.commit()
        except Exception:
            if db:
                await db.rollback()
            logging.exception("Failed to create product order transaction")
            return None

        if order_id is None:
            return None
        return await self.get_order(order_id)

    async def _create_product_order_simple(
        self,
        *,
        user_id: str,
        product_id: int,
        qty: int,
        status: OrderStatus,
        username: Optional[str] = None,
    ):
        """Fallback non-transactional product order creation used when no persistent conn."""
        product = await self.get_product(product_id)
        if not product or product.stock < qty:
            return None

        new_stock = product.stock - qty
        await self.update_product_stock(product_id, new_stock)

        order_data = {
            'user_id': user_id,
            'username': username,
            'product_items': [(product_id, qty)],
            'status': status.name,
        }

        return await self.create_order(order_data)
