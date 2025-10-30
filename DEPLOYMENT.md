# ASTU LEMAT Bot - Deployment Guide

This guide will help you deploy your Telegram bot to various platforms.

## Prerequisites

1. **Python 3.8+** installed on your system
2. **Git** for version control
3. **Telegram Bot Token** from @BotFather
4. **Staff Telegram User IDs** for admin access

## Local Development Setup

### 1. Clone and Setup

```bash
# Clone the repository
git clone <your-repo-url>
cd ASTU_LEMAT_BOT

# Create virtual environment
python -m venv venv

# Activate virtual environment
# On Windows:
venv\Scripts\activate
# On macOS/Linux:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Environment Configuration

Create a `.env` file in the root directory:

```env
# Telegram Bot Token (get from @BotFather)
TELEGRAM_BOT_TOKEN=your_bot_token_here

# Staff Chat IDs (comma-separated list of Telegram user IDs)
STAFF_CHAT_IDS=123456789,987654321

# Database path (optional, defaults to astu_bot.db)
DATABASE_PATH=astu_bot.db
```

### 3. Get Bot Token

1. Open Telegram and search for `@BotFather`
2. Send `/newbot` command
3. Follow the instructions to create your bot
4. Copy the token and add it to your `.env` file

### 4. Get Staff IDs

1. Add your bot to a group or message it directly
2. Use `@userinfobot` to get your Telegram user ID
3. Add the IDs to `STAFF_CHAT_IDS` in your `.env` file

### 5. Run Locally

```bash
python bot/bot.py
```

## Cloud Deployment Options

### Option 1: Railway (Recommended for Beginners)

Railway is a simple platform for deploying Python applications.

#### Setup Steps:

1. **Create Railway Account**

   - Go to [railway.app](https://railway.app)
   - Sign up with GitHub

2. **Connect Repository**

   - Click "New Project"
   - Select "Deploy from GitHub repo"
   - Choose your repository

3. **Configure Environment Variables**

   - Go to your project settings
   - Add environment variables:
     - `TELEGRAM_BOT_TOKEN`
     - `STAFF_CHAT_IDS`

4. **Deploy**
   - Railway will automatically detect Python and install dependencies
   - Your bot will be deployed and running

### Option 2: Heroku

#### Setup Steps:

1. **Install Heroku CLI**

   ```bash
   # Download from https://devcenter.heroku.com/articles/heroku-cli
   ```

2. **Create Heroku App**

   ```bash
   heroku login
   heroku create your-bot-name
   ```

3. **Add Buildpacks**

   ```bash
   heroku buildpacks:add heroku/python
   ```

4. **Set Environment Variables**

   ```bash
   heroku config:set TELEGRAM_BOT_TOKEN=your_token
   heroku config:set STAFF_CHAT_IDS=123456789,987654321
   ```

5. **Deploy**
   ```bash
   git add .
   git commit -m "Deploy bot"
   git push heroku main
   ```

### Option 3: DigitalOcean App Platform

#### Setup Steps:

1. **Create DigitalOcean Account**

   - Sign up at [digitalocean.com](https://digitalocean.com)

2. **Create App**

   - Go to App Platform
   - Click "Create App"
   - Connect your GitHub repository

3. **Configure App**

   - Select Python as runtime
   - Set build command: `pip install -r requirements.txt`
   - Set run command: `python bot/bot.py`

4. **Add Environment Variables**

   - Add `TELEGRAM_BOT_TOKEN`
   - Add `STAFF_CHAT_IDS`

5. **Deploy**
   - Click "Create Resources"
   - Your bot will be deployed

### Option 4: VPS (Virtual Private Server)

#### Setup Steps:

1. **Rent a VPS**

   - Choose a provider (DigitalOcean, Linode, Vultr, etc.)
   - Select Ubuntu 20.04 or newer

2. **Connect to Server**

   ```bash
   ssh root@your-server-ip
   ```

3. **Install Dependencies**

   ```bash
   # Update system
   apt update && apt upgrade -y

   # Install Python and pip
   apt install python3 python3-pip python3-venv -y

   # Install Git
   apt install git -y
   ```

4. **Clone and Setup**

   ```bash
   # Clone your repository
   git clone <your-repo-url>
   cd ASTU_LEMAT_BOT

   # Create virtual environment
   python3 -m venv venv
   source venv/bin/activate

   # Install dependencies
   pip install -r requirements.txt
   ```

5. **Create Environment File**

   ```bash
   nano .env
   # Add your environment variables
   ```

6. **Run with PM2 (Process Manager)**

   ```bash
   # Install PM2
   npm install -g pm2

   # Start the bot
   pm2 start bot/bot.py --name "astu-bot" --interpreter python3

   # Save PM2 configuration
   pm2 save
   pm2 startup
   ```

## Production Considerations

### 1. Database Management

The bot uses SQLite by default. For production:

- **SQLite**: Good for small to medium scale
- **PostgreSQL**: Better for larger scale (requires additional setup)
- **Backup**: Regularly backup your database file

### 2. Security

- Keep your bot token secret
- Use environment variables for sensitive data
- Regularly update dependencies
- Monitor bot logs for suspicious activity

### 3. Monitoring

- Set up logging to track bot usage
- Monitor database size and performance
- Set up alerts for bot downtime

### 4. Scaling

- The bot can handle multiple users simultaneously
- Consider using a more robust database for high traffic
- Implement rate limiting if needed

## Troubleshooting

### Common Issues:

1. **Bot not responding**

   - Check if the bot is running
   - Verify bot token is correct
   - Check server logs

2. **Database errors**

   - Ensure database file has write permissions
   - Check disk space
   - Verify database path in environment

3. **Import errors**
   - Make sure all dependencies are installed
   - Check Python version (3.8+ required)
   - Verify virtual environment is activated

### Getting Help:

1. Check the logs for error messages
2. Verify all environment variables are set
3. Test locally before deploying
4. Check the Telegram Bot API documentation

## Maintenance

### Regular Tasks:

1. **Update Dependencies**

   ```bash
   pip install --upgrade -r requirements.txt
   ```

2. **Backup Database**

   ```bash
   cp astu_bot.db astu_bot_backup_$(date +%Y%m%d).db
   ```

3. **Monitor Logs**

   - Check for errors
   - Monitor user activity
   - Track performance

4. **Update Bot Features**
   - Add new products/services
   - Improve user experience
   - Fix bugs

## Support

For issues and questions:

- Check the README.md file
- Review the code comments
- Create an issue in the repository
- Contact the development team

---

**Note**: This bot is designed for educational purposes at ASTU. Make sure to comply with all relevant policies and regulations when deploying in production.
