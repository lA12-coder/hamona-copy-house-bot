# ASTU LEMAT Bot

A Telegram bot for managing copy house services at ASTU (Adama Science and Technology University).

## Features

- **Order Management**: Users can place orders for various services (Printing, Photocopy, Lamination, etc.)
- **Delivery & Pickup**: Support for both delivery and pickup options
- **Staff Management**: Staff can manage orders, set store status, and control service availability
- **Payment Processing**: Integrated payment confirmation system
- **Real-time Notifications**: Automatic notifications for users and staff

## Services Available

- Printing
- Photocopy
- Lamination
- Binding
- Scanning
- Typing

## Setup

1. **Install Dependencies**:

   ```bash
   pip install -r requirements.txt
   ```

2. **Environment Variables**:
   Create a `.env` file with:

   ```
   TELEGRAM_BOT_TOKEN=your_bot_token_here
   STAFF_CHAT_IDS=123456789,987654321
   # Optional payment details shown to users
   BANK_NAME=CBE Bank
   BANK_ACCOUNT=1000616637545
   BANK_ACCOUNT_NAME=Lidet Admassu
   ```

3. **Get Bot Token**:

   - Message @BotFather on Telegram
   - Create a new bot with `/newbot`
   - Copy the token to your `.env` file

4. **Get Staff IDs**:

   - Add your bot to a group or message it directly
   - Use @userinfobot to get your Telegram user ID
   - Add staff IDs to the `STAFF_CHAT_IDS` environment variable

5. **Run the Bot**:

   ```bash
   # Option 1: Using the startup script (recommended)
   python start_bot.py

   # Option 2: Direct execution via simple runner
   python simple_start.py

   # Option 3: Docker (see Deployment section below)
   docker compose up -d
   ```

## User Commands

- `/start` - Welcome message and instructions
- `/help` - How to use the bot
- `/status` - Check if store is open and available services
- `/order` - Place a new order (services)
- `/products` - Browse and order stationary products

## Staff Commands

- `/set_open` - Open the store
- `/set_closed` - Close the store
- `/service_on <service>` - Enable a service
- `/service_off <service>` - Disable a service
- `/list_orders` - View all orders
- `/accept_order <id>` - Accept an order
- `/reject_order <id> [reason]` - Reject an order
- `/confirm_payment <id>` - Confirm payment for an order
- `/list_products` - View all products and stock levels
- `/add_stock <product_id> <quantity>` - Add stock to a product

## Order Flow

### Service Orders:

1. User sends `/order`
2. Bot checks if store is open
3. User selects service
4. User chooses delivery or pickup
5. For delivery: user provides time and address
6. Staff receives notification
7. Staff accepts/rejects order
8. For delivery: user uploads payment proof
9. Staff confirms payment
10. Order is fulfilled

### Product Orders:

1. User sends `/products`
2. Bot checks if store is open
3. User browses available products
4. User selects product and enters quantity
5. User confirms order
6. Staff receives notification
7. Staff processes order
8. Order is fulfilled

## Project Structure

```
ASTU_LEMAT_BOT/
├── bot/
│   └── bot.py              # Main bot implementation
├── models/
│   ├── order.py            # Order data model
│   ├── service.py          # Service data model
│   ├── store_state.py      # Store state management
│   └── product.py          # Product data model
├── services/
│   ├── Notification.py     # Notification service
│   ├── database.py         # SQLite async database manager
│   └── order_management.py # Order management logic
├── customexceptions/       # Custom exception classes
├── requirements.txt        # Python dependencies
└── README.md              # This file
```

## Development

The bot is built using:

- **python-telegram-bot**: Telegram Bot API wrapper
- **asyncio**: Asynchronous programming
- **dataclasses**: Data modeling
- **enums**: State management

## License

This project is for educational purposes at ASTU.

## Deployment

See `DEPLOYMENT.md` for Docker and non-Docker deployment guides, including environment variables, healthchecks, logging, and backup tips.
