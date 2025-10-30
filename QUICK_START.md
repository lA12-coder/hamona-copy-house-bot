# Quick Start Guide - ASTU LEMAT Bot

## 🚀 Your Bot is Ready!

The ASTU LEMAT Bot has been successfully completed with:

- ✅ Database integration (SQLite)
- ✅ Stationary products management
- ✅ Copy house services
- ✅ Staff management system
- ✅ Payment processing
- ✅ Real-time notifications

## 📋 Next Steps to Deploy

### 1. Create Environment File

Create a `.env` file in the root directory:

```env
TELEGRAM_BOT_TOKEN=your_bot_token_here
STAFF_CHAT_IDS=123456789,987654321
DATABASE_PATH=astu_bot.db
```

### 2. Get Your Bot Token

1. Open Telegram and search for `@BotFather`
2. Send `/newbot` command
3. Follow instructions to create your bot
4. Copy the token to your `.env` file

### 3. Get Staff IDs

1. Add your bot to a group or message it directly
2. Use `@userinfobot` to get your Telegram user ID
3. Add the IDs to `STAFF_CHAT_IDS` in your `.env` file

### 4. Activate Virtual Environment (if using myenv)

```bash
# Windows
myenv\Scripts\activate

# Linux/Mac
source myenv/bin/activate
```

### 5. Run the Bot

```bash
# Option 1: Using batch file (Windows - easiest)
run_bot.bat

# Option 2: Using startup script (recommended)
python start_bot.py

# Option 3: Direct execution
python bot/bot.py

# Option 4: Test first (recommended)
python test_bot.py
```

## 🌐 Deployment Options

### Local Development

- ✅ Dependencies installed
- ✅ Code compiled successfully
- ✅ Ready to run locally

### Cloud Deployment

Choose from these platforms:

1. **Railway** (Recommended for beginners)

   - Go to [railway.app](https://railway.app)
   - Connect your GitHub repository
   - Add environment variables
   - Deploy automatically

2. **Heroku**

   - Install Heroku CLI
   - Create app and set environment variables
   - Deploy with `git push heroku main`

3. **DigitalOcean App Platform**

   - Create account at [digitalocean.com](https://digitalocean.com)
   - Connect repository and configure environment

4. **VPS (Virtual Private Server)**
   - Rent a VPS (DigitalOcean, Linode, etc.)
   - Install Python and dependencies
   - Run with PM2 for process management

## 📊 Bot Features

### For Users:

- `/start` - Welcome message
- `/help` - Instructions
- `/status` - Check store status
- `/order` - Place service orders
- `/products` - Browse stationary items

### For Staff:

- `/set_open` - Open store
- `/set_closed` - Close store
- `/service_on <service>` - Enable service
- `/service_off <service>` - Disable service
- `/list_orders` - View orders
- `/accept_order <id>` - Accept order
- `/reject_order <id> [reason]` - Reject order
- `/confirm_payment <id>` - Confirm payment
- `/list_products` - View inventory
- `/add_stock <id> <qty>` - Add stock

## 🗄️ Database

The bot uses SQLite database (`astu_bot.db`) with tables for:

- Orders and order items
- Products and inventory
- Services and availability
- Store state management

## 🔧 Customization

You can easily customize:

- **Products**: Edit `_initialize_products()` in `bot/bot.py`
- **Services**: Edit `_initialize_services()` in `bot/bot.py`
- **Bank details**: Update in `staff_accept()` method
- **Messages**: Modify text in various methods

## 📞 Support

For issues:

1. Check the logs in `bot.log`
2. Verify environment variables
3. Test locally first
4. Check the full documentation in `README.md` and `DEPLOYMENT.md`

---

**🎉 Congratulations! Your ASTU LEMAT Bot is ready for deployment!**
