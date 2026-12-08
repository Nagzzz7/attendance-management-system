"""
Telegram Notification Module
Handles sending messages and files to Telegram with retry logic
"""

import logging
import time
from telegram import Bot
from telegram.error import TelegramError, NetworkError
import os

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class TelegramNotifier:
    """Telegram bot for sending attendance reports"""
    
    def __init__(self, token="8540080603:AAELfMhIY2peaLJl4t7pd3yxTm7gx5-XQTc", 
                 chat_id="7714598339"):
        self.token = token
        self.chat_id = chat_id
        self.bot = None
        self.message_queue = []
        
        try:
            self.bot = Bot(token=self.token)
            logger.info("Telegram bot initialized")
        except Exception as e:
            logger.error(f"Failed to initialize Telegram bot: {e}")
    
    def send_message(self, text, max_retries=3):
        """
        Send text message with retry logic
        Returns: bool (success)
        """
        if self.bot is None:
            logger.error("Telegram bot not initialized")
            return False
        
        for attempt in range(max_retries):
            try:
                self.bot.send_message(chat_id=self.chat_id, text=text)
                logger.info(f"✓ Message sent to Telegram: {text[:50]}...")
                return True
                
            except NetworkError as e:
                wait_time = 2 ** attempt  # Exponential backoff: 1s, 2s, 4s
                logger.warning(f"Network error (attempt {attempt + 1}/{max_retries}): {e}")
                if attempt < max_retries - 1:
                    time.sleep(wait_time)
                    
            except TelegramError as e:
                logger.error(f"Telegram error: {e}")
                return False
                
            except Exception as e:
                logger.error(f"Unexpected error sending message: {e}")
                return False
        
        logger.error("Failed to send message after all retries")
        self.queue_message(text)
        return False
    
    def send_document(self, file_path, caption="", max_retries=3):
        """
        Send document (Excel/PDF) with retry logic
        Returns: bool (success)
        """
        if self.bot is None:
            logger.error("Telegram bot not initialized")
            return False
        
        if not os.path.exists(file_path):
            logger.error(f"File not found: {file_path}")
            return False
        
        if os.path.getsize(file_path) == 0:
            logger.error(f"File is empty: {file_path}")
            return False
        
        for attempt in range(max_retries):
            try:
                with open(file_path, 'rb') as file:
                    self.bot.send_document(
                        chat_id=self.chat_id,
                        document=file,
                        caption=caption,
                        filename=os.path.basename(file_path)
                    )
                logger.info(f"✓ Document sent to Telegram: {os.path.basename(file_path)}")
                return True
                
            except NetworkError as e:
                wait_time = 2 ** attempt
                logger.warning(f"Network error (attempt {attempt + 1}/{max_retries}): {e}")
                if attempt < max_retries - 1:
                    time.sleep(wait_time)
                    
            except TelegramError as e:
                logger.error(f"Telegram error: {e}")
                return False
                
            except Exception as e:
                logger.error(f"Unexpected error sending document: {e}")
                return False
        
        logger.error(f"Failed to send document after all retries: {file_path}")
        return False
    
    def send_reports(self, excel_path, pdf_path, mode="auto"):
        """
        Send both Excel and PDF reports
        Returns: bool (success)
        """
        success = True
        
        # Send message first
        message = f"📊 Attendance Report ({mode.upper()} MODE)\n"
        message += f"Generated at: {time.strftime('%Y-%m-%d %H:%M:%S')}"
        
        if not self.send_message(message):
            success = False
        
        # Small delay between messages
        time.sleep(0.5)
        
        # Send Excel
        if os.path.exists(excel_path):
            if not self.send_document(excel_path, caption="📗 Excel Report"):
                success = False
            time.sleep(0.5)
        else:
            logger.warning(f"Excel file not found: {excel_path}")
            success = False
        
        # Send PDF
        if os.path.exists(pdf_path):
            if not self.send_document(pdf_path, caption="📕 PDF Report"):
                success = False
        else:
            logger.warning(f"PDF file not found: {pdf_path}")
            success = False
        
        if success:
            logger.info("✓ All reports sent to Telegram successfully")
        else:
            logger.warning("⚠ Some reports failed to send")
        
        return success
    
    def queue_message(self, message):
        """Queue message for later retry"""
        self.message_queue.append({
            'type': 'message',
            'content': message,
            'timestamp': time.time()
        })
        logger.info(f"Message queued for later: {message[:50]}...")
    
    def retry_queued_messages(self):
        """Retry sending queued messages"""
        if not self.message_queue:
            return
        
        logger.info(f"Retrying {len(self.message_queue)} queued messages...")
        
        failed_messages = []
        
        for item in self.message_queue:
            if item['type'] == 'message':
                if not self.send_message(item['content'], max_retries=1):
                    failed_messages.append(item)
        
        self.message_queue = failed_messages
        
        if self.message_queue:
            logger.warning(f"{len(self.message_queue)} messages still in queue")
        else:
            logger.info("All queued messages sent successfully")
    
    def test_connection(self):
        """Test Telegram bot connection"""
        try:
            if self.bot is None:
                return False
            
            me = self.bot.get_me()
            logger.info(f"Telegram bot connected: @{me.username}")
            return True
            
        except Exception as e:
            logger.error(f"Telegram connection test failed: {e}")
            return False
