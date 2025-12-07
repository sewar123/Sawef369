import telebot
from telebot import types
import re
import time
from datetime import datetime, timedelta
import traceback
import sys
import random
from threading import Timer

# تهيئة البوت
bot = telebot.TeleBot("8265099342:AAH4HO7vS-zUMNKlKBPdVxz2YXgKSLF8uY0")

# تخزين مؤقت في الذاكرة
class TemporaryStorage:
    def __init__(self):
        self.users = {}
        self.messages = []
        self.banned_words = []
        self.admins = []
        self.message_counter = 0
        self.sent_messages = {}
        self.waiting_users = {
            'search_male': [],    # مستخدمين يبحثون عن ذكر
            'search_female': [],  # مستخدمين يبحثون عن انثى
            'search_random': []   # مستخدمين يبحثون بشكل عشوائي
        }
        self.chat_pairs = {}
        self.pending_requests = {}
        self.general_chat_users = set()
        self.last_name_change = {}  # تخزين آخر مرة غير فيها المستخدم اسمه
        
    def get_user(self, user_id):
        return self.users.get(user_id)
    
    def get_user_by_alias(self, alias):
        for user in self.users.values():
            if user.get('alias') == alias:
                return user
        return None
    
    def register_user(self, user_id, username, gender, alias):
        self.users[user_id] = {
            'username': username,
            'gender': gender,
            'alias': alias,
            'registered': True,
            'banned': False,
            'join_date': datetime.now(),
            'user_id': user_id,
            'last_name_change': datetime.now()  # تعيين وقت التسجيل كآخر تغيير للاسم
        }
    
    def can_change_name(self, user_id):
        """التحقق إذا كان المستخدم يمكنه تغيير الاسم (مرة كل 24 ساعة)"""
        user = self.get_user(user_id)
        if not user:
            return False
            
        last_change = user.get('last_name_change')
        if not last_change:
            return True
            
        time_since_last_change = datetime.now() - last_change
        return time_since_last_change >= timedelta(hours=24)
    
    def update_user_alias(self, user_id, new_alias):
        """تحديث الاسم المستعار للمستخدم"""
        user = self.get_user(user_id)
        if user:
            user['alias'] = new_alias
            user['last_name_change'] = datetime.now()
            return True
        return False
    
    def get_all_users(self):
        return [user_id for user_id, user in self.users.items() 
                if user.get('registered') and not user.get('banned')]
    
    def add_to_waiting(self, user_id, search_type):
        user = self.get_user(user_id)
        if not user:
            return False
        
        # إزالة المستخدم من جميع قوائم الانتظار أولاً
        self.remove_from_waiting(user_id)
        
        # إضافة المستخدم إلى قائمة الانتظار المناسبة
        if search_type == "male":
            self.waiting_users['search_male'].append(user_id)
        elif search_type == "female":
            self.waiting_users['search_female'].append(user_id)
        elif search_type == "random":
            self.waiting_users['search_random'].append(user_id)
        
        return True
    
    def remove_from_waiting(self, user_id):
        for queue in self.waiting_users.values():
            if user_id in queue:
                queue.remove(user_id)
        return True
    
    def find_partner(self, user_id, search_type):
        user = self.get_user(user_id)
        if not user:
            return None
        
        available_partners = []
        
        # البحث عن شريك بناءً على نوع البحث والجنس
        if search_type == "male":
            # البحث عن ذكر - يمكن لأي جنس البحث عن ذكر
            for partner_id in self.waiting_users['search_male']:
                if partner_id != user_id:
                    partner = self.get_user(partner_id)
                    if partner and partner['gender'] == "ذكر":
                        available_partners.append(partner_id)
            
            for partner_id in self.waiting_users['search_female']:
                if partner_id != user_id:
                    partner = self.get_user(partner_id)
                    if partner and partner['gender'] == "ذكر":
                        available_partners.append(partner_id)
            
            for partner_id in self.waiting_users['search_random']:
                if partner_id != user_id:
                    partner = self.get_user(partner_id)
                    if partner and partner['gender'] == "ذكر":
                        available_partners.append(partner_id)
                        
        elif search_type == "female":
            # البحث عن انثى - يمكن لأي جنس البحث عن انثى
            for partner_id in self.waiting_users['search_male']:
                if partner_id != user_id:
                    partner = self.get_user(partner_id)
                    if partner and partner['gender'] == "انثى":
                        available_partners.append(partner_id)
            
            for partner_id in self.waiting_users['search_female']:
                if partner_id != user_id:
                    partner = self.get_user(partner_id)
                    if partner and partner['gender'] == "انثى":
                        available_partners.append(partner_id)
            
            for partner_id in self.waiting_users['search_random']:
                if partner_id != user_id:
                    partner = self.get_user(partner_id)
                    if partner and partner['gender'] == "انثى":
                        available_partners.append(partner_id)
                        
        elif search_type == "random":
            # بحث عشوائي - يمكن الربط مع أي جنس
            for partner_id in self.waiting_users['search_male']:
                if partner_id != user_id:
                    available_partners.append(partner_id)
            
            for partner_id in self.waiting_users['search_female']:
                if partner_id != user_id:
                    available_partners.append(partner_id)
            
            for partner_id in self.waiting_users['search_random']:
                if partner_id != user_id:
                    available_partners.append(partner_id)
        
        # إزالة التكرارات
        available_partners = list(set(available_partners))
        
        if available_partners:
            return random.choice(available_partners)
        
        return None
    
    def create_chat_pair(self, user1_id, user2_id):
        if user1_id == user2_id:
            return False
            
        self.chat_pairs[user1_id] = user2_id
        self.chat_pairs[user2_id] = user1_id
        
        # إزالة كلا المستخدمين من قوائم الانتظار
        self.remove_from_waiting(user1_id)
        self.remove_from_waiting(user2_id)
        self.remove_from_general_chat(user1_id)
        self.remove_from_general_chat(user2_id)
        
        return True
    
    def break_chat_pair(self, user_id):
        if user_id in self.chat_pairs:
            partner_id = self.chat_pairs[user_id]
            del self.chat_pairs[user_id]
            if partner_id in self.chat_pairs:
                del self.chat_pairs[partner_id]
            return partner_id
        return None
    
    def send_message_to_partner(self, user_id, message_text):
        if user_id in self.chat_pairs:
            partner_id = self.chat_pairs[user_id]
            user = self.get_user(user_id)
            if user and partner_id:
                try:
                    gender_emoji = "👨" if user['gender'] == "ذكر" else "👩"
                    message_format = f"<blockquote>👤 {gender_emoji} {user['alias']}</blockquote>\n\n{message_text}"
                    bot.send_message(partner_id, message_format, parse_mode='HTML')
                    return True
                except Exception as e:
                    print(f"Error sending to partner: {e}")
        return False
    
    def add_pending_request(self, target_user_id, requester_user_id):
        self.pending_requests[target_user_id] = requester_user_id
        return True
    
    def remove_pending_request(self, target_user_id):
        if target_user_id in self.pending_requests:
            del self.pending_requests[target_user_id]
            return True
        return False
    
    def get_pending_request(self, target_user_id):
        return self.pending_requests.get(target_user_id)
    
    def add_to_general_chat(self, user_id):
        self.general_chat_users.add(user_id)
        
    def remove_from_general_chat(self, user_id):
        if user_id in self.general_chat_users:
            self.general_chat_users.remove(user_id)
            
    def is_in_general_chat(self, user_id):
        return user_id in self.general_chat_users
    
    def get_general_chat_users(self):
        return list(self.general_chat_users)
    
    def add_banned_word(self, word):
        word_lower = word.lower()
        if word_lower not in self.banned_words:
            self.banned_words.append(word_lower)
            return True
        return False
    
    def remove_banned_word(self, word):
        word_lower = word.lower()
        if word_lower in self.banned_words:
            self.banned_words.remove(word_lower)
            return True
        return False
    
    def get_banned_words(self):
        return self.banned_words.copy()
    
    def check_banned_words(self, text):
        text_lower = text.lower()
        for word in self.banned_words:
            if word in text_lower:
                return True
        return False
    
    def ban_user(self, alias):
        for user in self.users.values():
            if user.get('alias') == alias:
                user['banned'] = True
                break
    
    def unban_user(self, alias):
        for user in self.users.values():
            if user.get('alias') == alias:
                user['banned'] = False
                break
    
    def save_message(self, user_id, alias, gender, message_text, reply_to_message_id=None, reply_to_alias=None, reply_to_text=None):
        self.message_counter += 1
        message = {
            'message_id': self.message_counter,
            'user_id': user_id,
            'alias': alias,
            'gender': gender,
            'message_text': message_text,
            'reply_to_message_id': reply_to_message_id,
            'reply_to_alias': reply_to_alias,
            'reply_to_text': reply_to_text,
            'timestamp': datetime.now()
        }
        self.messages.append(message)
        return self.message_counter
    
    def get_message_by_id(self, message_id):
        for message in self.messages:
            if message['message_id'] == message_id:
                return message
        return None
    
    def save_sent_message(self, user_id, sent_message_id, original_message_id):
        if user_id not in self.sent_messages:
            self.sent_messages[user_id] = {}
        self.sent_messages[user_id][sent_message_id] = original_message_id
    
    def get_original_message_id(self, user_id, sent_message_id):
        if user_id in self.sent_messages and sent_message_id in self.sent_messages[user_id]:
            return self.sent_messages[user_id][sent_message_id]
        return None
    
    def get_stats(self):
        total_users = len([user for user in self.users.values() if user.get('registered')])
        male_users = len([user for user in self.users.values() if user.get('gender') == 'ذكر' and user.get('registered')])
        female_users = len([user for user in self.users.values() if user.get('gender') == 'انثى' and user.get('registered')])
        total_messages = len(self.messages)
        
        # إحصائيات قوائم الانتظار
        waiting_male = len(self.waiting_users['search_male'])
        waiting_female = len(self.waiting_users['search_female'])
        waiting_random = len(self.waiting_users['search_random'])
        total_waiting = waiting_male + waiting_female + waiting_random
        
        # المحادثات النشطة
        active_chats = len(self.chat_pairs) // 2
        
        # المستخدمين في الدردشة العامة
        general_chat_count = len(self.general_chat_users)
        
        return total_users, male_users, female_users, total_messages, total_waiting, active_chats, general_chat_count

# إنشاء التخزين المؤقت
storage = TemporaryStorage()

# إضافة مشرف افتراضي
ADMIN_IDS = [5504502257]

# معالجة الأمر /start
@bot.message_handler(commands=['start'])
def send_welcome(message):
    try:
        user_id = message.from_user.id
        user = storage.get_user(user_id)
        
        if user_id in ADMIN_IDS:
            admin_panel(message)
            return
        
        if user and user.get('registered'):
            show_main_menu(message.chat.id, user_id)
        else:
            welcome_message = "<b>✨ أهلاً وسهلاً بك في بوت الدردشة العامة! 🎉</b>\n\n<blockquote>🤖 هذا البوت يتيح لك الدردشة مع الآخرين بشكل <b>مجهول</b> وآمن</blockquote>\n\n<code>📋 قواعد البوت:</code>\n• ❌ ممنوع نشر الروابط\n• ❌ ممنوع الإساءة أو التنمر\n• ❌ ممنوع المحتوى غير الأخلاقي\n• ✅ الالتزام بالأدب والاحترام\n\n<i>⚡ استمتع بتجربة دردشة فريدة! 🚀</i>"
            
            bot.send_message(message.chat.id, welcome_message, parse_mode='HTML')
            
            gender_markup = types.InlineKeyboardMarkup()
            male_btn = types.InlineKeyboardButton("👨 ذكر", callback_data="gender_male")
            female_btn = types.InlineKeyboardButton("👩 انثى", callback_data="gender_female")
            gender_markup.add(male_btn, female_btn)
            
            bot.send_message(message.chat.id, "🎭 <b>اختر جنسك:</b>", parse_mode='HTML', reply_markup=gender_markup)
    except Exception as e:
        print(f"Error in send_welcome: {e}")
        traceback.print_exc()

# إضافة أمر تغيير الاسم المستعار
@bot.message_handler(commands=['changename'])
def change_name_command(message):
    try:
        user_id = message.from_user.id
        user = storage.get_user(user_id)
        
        if not user:
            bot.send_message(message.chat.id, "❌ <b>يجب التسجيل أولاً!</b>\n🚀 أرسل /start للبدء", parse_mode='HTML')
            return
        
        # التحقق إذا كان يمكن تغيير الاسم
        if not storage.can_change_name(user_id):
            last_change = user.get('last_name_change', datetime.now())
            next_change_time = last_change + timedelta(hours=24)
            time_left = next_change_time - datetime.now()
            hours_left = int(time_left.total_seconds() // 3600)
            minutes_left = int((time_left.total_seconds() % 3600) // 60)
            
            time_message = f"⏰ <b>لا يمكنك تغيير الاسم الآن</b>\n\n"
            if hours_left > 0:
                time_message += f"<code>⏳ متبقي:</code> {hours_left} ساعة و {minutes_left} دقيقة\n\n"
            else:
                time_message += f"<code>⏳ متبقي:</code> {minutes_left} دقيقة\n\n"
            
            time_message += "✨ <i>يمكنك تغيير اسمك المستعار مرة كل 24 ساعة</i>"
            
            bot.send_message(message.chat.id, time_message, parse_mode='HTML')
            return
        
        # إذا كان يمكن تغيير الاسم
        msg = bot.send_message(message.chat.id, "✍️ <b>أدخل اسمك المستعار الجديد:</b>", parse_mode='HTML')
        bot.register_next_step_handler(msg, process_new_alias)
        
    except Exception as e:
        print(f"Error in change_name_command: {e}")
        traceback.print_exc()

def process_new_alias(message):
    try:
        user_id = message.from_user.id
        new_alias = message.text.strip()
        
        if len(new_alias) < 2:
            msg = bot.send_message(message.chat.id, "❌ <b>الاسم قصير جداً!</b>\n✍️ أدخل اسم مستعار مناسب:", parse_mode='HTML')
            bot.register_next_step_handler(msg, process_new_alias)
            return
        
        # التحقق إذا كان الاسم مستخدم مسبقاً
        existing_user = storage.get_user_by_alias(new_alias)
        if existing_user and existing_user['user_id'] != user_id:
            msg = bot.send_message(message.chat.id, "❌ <b>هذا الاسم مستخدم مسبقاً!</b>\n✍️ اختر اسم مستعار آخر:", parse_mode='HTML')
            bot.register_next_step_handler(msg, process_new_alias)
            return
        
        # تحديث الاسم المستعار
        if storage.update_user_alias(user_id, new_alias):
            success_message = f"<b>✅ تم تغيير الاسم المستعار بنجاح</b>\n\n<code>🎭 الاسم الجديد:</code> {new_alias}\n\n✨ <i>يمكنك تغيير الاسم مرة أخرى بعد 24 ساعة</i>"
            bot.send_message(message.chat.id, success_message, parse_mode='HTML')
            show_main_menu(message.chat.id, user_id)
        else:
            bot.send_message(message.chat.id, "❌ <b>حدث خطأ في تغيير الاسم!</b>", parse_mode='HTML')
        
    except Exception as e:
        print(f"Error in process_new_alias: {e}")
        traceback.print_exc()

def show_main_menu(chat_id, user_id=None, message_id=None):
    try:
        user = storage.get_user(user_id) if user_id else None
        
        if user_id and not user:
            return
        
        in_chat = user_id in storage.chat_pairs if user_id else False
        in_general_chat = storage.is_in_general_chat(user_id) if user_id else False
        
        menu_message_parts = [
            "<b>🚀 SWALF - سوالف</b>",
            "",
            "<blockquote>💬 بوت الدردشة العامة المجهولة</blockquote>",
            ""
        ]
        
        if user:
            menu_message_parts.extend([
                f"<code>🎭 الاسم المستعار:</code> {user['alias']}",
                f"<code>👤 الجنس:</code> {user['gender']}",
                ""
            ])
            
            # إظهار معلومات تغيير الاسم إذا كان متاحاً
            if storage.can_change_name(user_id):
                menu_message_parts.append("🔄 <i>يمكنك تغيير اسمك الآن باستخدام /changename</i>")
            else:
                last_change = user.get('last_name_change', datetime.now())
                next_change_time = last_change + timedelta(hours=24)
                time_left = next_change_time - datetime.now()
                hours_left = int(time_left.total_seconds() // 3600)
                minutes_left = int((time_left.total_seconds() % 3600) // 60)
                
                if hours_left > 0:
                    menu_message_parts.append(f"⏳ <i>تغيير الاسم متاح بعد: {hours_left} ساعة و {minutes_left} دقيقة</i>")
                else:
                    menu_message_parts.append(f"⏳ <i>تغيير الاسم متاح بعد: {minutes_left} دقيقة</i>")
            
            menu_message_parts.append("")
        
        if in_chat:
            menu_message_parts.append("<b>💬 أنت في محادثة خاصة - استخدم زر المغادرة للخروج</b>")
        elif in_general_chat:
            menu_message_parts.append("<b>💬 أنت في الدردشة العامة - استخدم زر الإغلاق للخروج</b>")
        else:
            menu_message_parts.append("<i>✨ اختر نوع البحث لبدء محادثة جديدة</i>")
        
        menu_message_parts.extend([
            "",
            "🚪 <b>استخدم /leave لمغادرة أي محادثة</b>",
            "✍️ <b>استخدم /changename لتغيير اسمك المستعار</b>"
        ])
        
        menu_message = "\n".join(menu_message_parts)
        
        markup = types.InlineKeyboardMarkup(row_width=2)
        
        bot_name_btn = types.InlineKeyboardButton("🤖 SWALF - سوالف", callback_data="bot_name")
        search_male_btn = types.InlineKeyboardButton("👨 بحث عن ذكر", callback_data="search_male")
        search_female_btn = types.InlineKeyboardButton("👩 بحث عن انثى", callback_data="search_female")
        search_random_btn = types.InlineKeyboardButton("🎲 بحث عشوائي", callback_data="search_random")
        rules_btn = types.InlineKeyboardButton("📋 القواعد", callback_data="show_rules")
        general_chat_btn = types.InlineKeyboardButton("💬 دردشة عامة", callback_data="general_chat")
        search_specific_btn = types.InlineKeyboardButton("🔍 بحث عن مستخدم", callback_data="search_specific")
      
        
        if in_chat:
            leave_btn = types.InlineKeyboardButton("🚪 مغادرة المحادثة", callback_data="leave_chat")
            markup.add(leave_btn)
        elif in_general_chat:
            close_general_btn = types.InlineKeyboardButton("🚪 إغلاق الدردشة العامة", callback_data="close_general_chat")
            markup.add(close_general_btn)
        
        markup.add(bot_name_btn)
        
        if not in_chat and not in_general_chat:
            markup.add(search_male_btn, search_female_btn)
            markup.add(search_random_btn)
            markup.add(rules_btn, general_chat_btn)
            markup.add(search_specific_btn)
   
        
        if message_id:
            try:
                bot.edit_message_text(chat_id=chat_id, message_id=message_id, text=menu_message, parse_mode='HTML', reply_markup=markup)
                return
            except Exception as e:
                print(f"Cannot edit message, sending new one: {e}")
        
        bot.send_message(chat_id, menu_message, parse_mode='HTML', reply_markup=markup)
            
    except Exception as e:
        print(f"Error in show_main_menu: {e}")
        traceback.print_exc()

@bot.callback_query_handler(func=lambda call: call.data == "change_name")
def handle_change_name_callback(call):
    try:
        user_id = call.from_user.id
        change_name_command(call.message)
    except Exception as e:
        print(f"Error in handle_change_name_callback: {e}")
        traceback.print_exc()








@bot.callback_query_handler(func=lambda call: call.data.startswith('gender_'))
def handle_gender_selection(call):
    try:
        user_id = call.from_user.id
        gender = "ذكر" if call.data == "gender_male" else "انثى"
        
        msg = bot.send_message(call.message.chat.id, f"🎭 <b>تم اختيار:</b> {gender}\n\n✍️ <i>الآن أدخل اسمك المستعار:</i>", parse_mode='HTML')
        bot.register_next_step_handler(msg, process_alias, gender)
    except Exception as e:
        print(f"Error in handle_gender_selection: {e}")
        traceback.print_exc()

def process_alias(message, gender):
    try:
        user_id = message.from_user.id
        alias = message.text.strip()
        
        if len(alias) < 2:
            msg = bot.send_message(message.chat.id, "❌ <b>الاسم قصير جداً!</b>\n✍️ أدخل اسم مستعار مناسب:", parse_mode='HTML')
            bot.register_next_step_handler(msg, process_alias, gender)
            return
        
        existing_user = storage.get_user_by_alias(alias)
        if existing_user:
            msg = bot.send_message(message.chat.id, "❌ <b>هذا الاسم مستخدم مسبقاً!</b>\n✍️ اختر اسم مستعار آخر:", parse_mode='HTML')
            bot.register_next_step_handler(msg, process_alias, gender)
            return
        
        storage.register_user(user_id, message.from_user.username, gender, alias)
        
        success_message = f"<b>✅ تم تسجيلك بالبوت بنجاح</b>\n\n<code>🎭 الاسم المستعار:</code> {alias}\n<code>👤 الجنس:</code> {gender}\n\n✨ <b>تم تفعيل حسابك بنجاح! يمكنك الآن استخدام جميع ميزات البوت</b>\n\n🚪 <b>استخدم /leave لمغادرة أي محادثة</b>"
        
        bot.send_message(message.chat.id, success_message, parse_mode='HTML')
        show_main_menu(message.chat.id, user_id)
        
    except Exception as e:
        print(f"Error in process_alias: {e}")
        traceback.print_exc()

@bot.callback_query_handler(func=lambda call: call.data in [
    "bot_name", "search_male", "search_female", "search_random", 
    "search_specific", "general_chat", "leave_chat", "show_rules", "close_general_chat"
])
def handle_main_menu_actions(call):
    try:
        user_id = call.from_user.id
        user = storage.get_user(user_id)
        
        if not user:
            return
        
        action = call.data
        
        if action == "bot_name":
            show_main_menu(call.message.chat.id, user_id, call.message.message_id)
        elif action == "search_male":
            search_for_partner(call, "male")
        elif action == "search_female":
            search_for_partner(call, "female")
        elif action == "search_random":
            search_for_partner(call, "random")
        elif action == "search_specific":
            search_specific_user(call)
        elif action == "general_chat":
            start_general_chat(call)
        elif action == "leave_chat":
            confirm_leave_chat(call)
        elif action == "show_rules":
            show_rules(call)
        elif action == "close_general_chat":
            close_general_chat(call)
            
    except Exception as e:
        print(f"Error in handle_main_menu_actions: {e}")
        traceback.print_exc()

@bot.message_handler(commands=['leave'])
def leave_command(message):
    try:
        user_id = message.from_user.id
        user = storage.get_user(user_id)
        
        if not user:
            return
        
        if user_id in storage.chat_pairs:
            confirm_leave_command(message)
            return
            
        if storage.is_in_general_chat(user_id):
            close_general_command(message)
            return
        
        bot.send_message(message.chat.id, "❌ <b>لست في أي محادثة حالياً!</b>", parse_mode='HTML')
        show_main_menu(message.chat.id, user_id)
        
    except Exception as e:
        print(f"Error in leave_command: {e}")
        traceback.print_exc()

def confirm_leave_command(message):
    try:
        user_id = message.from_user.id
        
        if user_id not in storage.chat_pairs:
            bot.send_message(message.chat.id, "❌ <b>لست في محادثة حالياً!</b>", parse_mode='HTML')
            return
        
        confirm_message = "<b>🚪 تأكيد المغادرة</b>\n\n⚠️ <i>هل أنت متأكد من أنك تريد مغادرة المحادثة؟</i>"
        
        markup = types.InlineKeyboardMarkup()
        confirm_btn = types.InlineKeyboardButton("✅ نعم، مغادرة", callback_data="confirm_leave")
        cancel_btn = types.InlineKeyboardButton("❌ إلغاء", callback_data="cancel_leave")
        markup.add(confirm_btn, cancel_btn)
        
        bot.send_message(message.chat.id, confirm_message, parse_mode='HTML', reply_markup=markup)
        
    except Exception as e:
        print(f"Error in confirm_leave_command: {e}")
        traceback.print_exc()

def close_general_command(message):
    try:
        user_id = message.from_user.id
        storage.remove_from_general_chat(user_id)
        
        bot.send_message(message.chat.id, "🚪 <b>تم إغلاق الدردشة العامة</b>", parse_mode='HTML')
        show_main_menu(message.chat.id, user_id)
        
    except Exception as e:
        print(f"Error in close_general_command: {e}")
        traceback.print_exc()

def search_for_partner(call, search_type):
    try:
        user_id = call.from_user.id
        user = storage.get_user(user_id)
        
        if not user:
            return
        
        if user_id in storage.chat_pairs:
            bot.answer_callback_query(call.id, "❌ أنت في محادثة خاصة! اترك المحادثة أولاً")
            return
            
        if storage.is_in_general_chat(user_id):
            bot.answer_callback_query(call.id, "❌ أنت في الدردشة العامة! أغلق الدردشة أولاً")
            return
        
        # إضافة المستخدم إلى قائمة الانتظار المناسبة
        storage.add_to_waiting(user_id, search_type)
        
        # البحث عن شريك
        partner_id = storage.find_partner(user_id, search_type)
        
        if partner_id and partner_id != user_id:
            if storage.create_chat_pair(user_id, partner_id):
                partner_user = storage.get_user(partner_id)
                
                success_message = f"<b>✅ تم ربطك مع مستخدم بنجاح</b>\n\n<code>🎭 الاسم المستعار:</code> {partner_user['alias']}\n<code>👤 الجنس:</code> {partner_user['gender']}\n<code>📅 تاريخ الانضمام:</code> {partner_user['join_date'].strftime('%Y-%m-%d')}\n\n💬 <i>يمكنك الآن إرسال الرسائل وسيتم توصيلها للطرف الآخر</i>\n\n🚪 <b>استخدم /leave لمغادرة المحادثة</b>"
                
                bot.edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id, text=success_message, parse_mode='HTML')
                
                partner_success_message = f"<b>✅ تم ربطك مع مستخدم بنجاح</b>\n\n<code>🎭 الاسم المستعار:</code> {user['alias']}\n<code>👤 الجنس:</code> {user['gender']}\n<code>📅 تاريخ الانضمام:</code> {user['join_date'].strftime('%Y-%m-%d')}\n\n💬 <i>يمكنك الآن إرسال الرسائل وسيتم توصيلها للطرف الآخر</i>\n\n🚪 <b>استخدم /leave لمغادرة المحادثة</b>"
                
                markup = types.InlineKeyboardMarkup()
                leave_btn = types.InlineKeyboardButton("🚪 مغادرة المحادثة", callback_data="leave_chat")
                markup.add(leave_btn)
                
                bot.send_message(partner_id, partner_success_message, parse_mode='HTML', reply_markup=markup)
            else:
                bot.answer_callback_query(call.id, "❌ حدث خطأ في الربط!")
            
        else:
            search_types = {
                "male": "👨 ذكر",
                "female": "👩 انثى", 
                "random": "🎲 عشوائي"
            }
            
            waiting_message = f"<b>🔍 جاري البحث عن {search_types[search_type]}...</b>\n\n⏳ <i>يتم البحث عن شريك مناسب لك</i>\n\n✨ <b>تم إضافتك لقائمة الانتظار</b>\n\n📊 <code>المستخدمين في الانتظار:</code>\n• بحث عن ذكر: {len(storage.waiting_users['search_male'])}\n• بحث عن انثى: {len(storage.waiting_users['search_female'])}\n• بحث عشوائي: {len(storage.waiting_users['search_random'])}"
            
            markup = types.InlineKeyboardMarkup()
            cancel_btn = types.InlineKeyboardButton("❌ إلغاء البحث", callback_data="cancel_search")
            markup.add(cancel_btn)
            
            bot.edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id, text=waiting_message, parse_mode='HTML', reply_markup=markup)
            
    except Exception as e:
        print(f"Error in search_for_partner: {e}")
        traceback.print_exc()

def search_specific_user(call):
    try:
        user_id = call.from_user.id
        user = storage.get_user(user_id)
        
        if not user:
            return
        
        if user_id in storage.chat_pairs:
            bot.answer_callback_query(call.id, "❌ أنت في محادثة خاصة! اترك المحادثة أولاً")
            return
            
        if storage.is_in_general_chat(user_id):
            bot.answer_callback_query(call.id, "❌ أنت في الدردشة العامة! أغلق الدردشة أولاً")
            return
        
        msg = bot.send_message(call.message.chat.id, "✍️ <b>أدخل الاسم المستعار للمستخدم الذي تريد البحث عنه:</b>", parse_mode='HTML')
        bot.register_next_step_handler(msg, process_specific_search)
        
    except Exception as e:
        print(f"Error in search_specific_user: {e}")
        traceback.print_exc()

def process_specific_search(message):
    try:
        user_id = message.from_user.id
        target_alias = message.text.strip()
        
        target_user = storage.get_user_by_alias(target_alias)
        
        if not target_user:
            bot.send_message(message.chat.id, "❌ <b>لم يتم العثور على المستخدم!</b>", parse_mode='HTML')
            show_main_menu(message.chat.id, user_id)
            return
        
        if target_user['user_id'] == user_id:
            bot.send_message(message.chat.id, "❌ <b>لا يمكنك البحث عن نفسك!</b>", parse_mode='HTML')
            show_main_menu(message.chat.id, user_id)
            return
        
        if target_user['user_id'] in storage.chat_pairs:
            bot.send_message(message.chat.id, "❌ <b>المستخدم مشغول حالياً في محادثة!</b>", parse_mode='HTML')
            show_main_menu(message.chat.id, user_id)
            return
        
        if storage.is_in_general_chat(target_user['user_id']):
            bot.send_message(message.chat.id, "❌ <b>المستخدم مشغول حالياً في الدردشة العامة!</b>", parse_mode='HTML')
            show_main_menu(message.chat.id, user_id)
            return
        
        requester = storage.get_user(user_id)
        
        request_message = f"<b>📩 طلب محادثة جديد</b>\n\n<code>🎭 الاسم المستعار:</code> {requester['alias']}\n<code>👤 الجنس:</code> {requester['gender']}\n<code>📅 تاريخ الانضمام:</code> {requester['join_date'].strftime('%Y-%m-%d')}\n\n💬 <i>يريد بدء محادثة معك</i>"
        
        markup = types.InlineKeyboardMarkup()
        accept_btn = types.InlineKeyboardButton("✅ قبول", callback_data=f"accept_request_{user_id}")
        reject_btn = types.InlineKeyboardButton("❌ رفض", callback_data=f"reject_request_{user_id}")
        markup.add(accept_btn, reject_btn)
        
        bot.send_message(target_user['user_id'], request_message, parse_mode='HTML', reply_markup=markup)
        
        storage.add_pending_request(target_user['user_id'], user_id)
        
        bot.send_message(message.chat.id, f"✅ <b>تم إرسال طلب محادثة إلى:</b> {target_alias}", parse_mode='HTML')
        show_main_menu(message.chat.id, user_id)
        
    except Exception as e:
        print(f"Error in process_specific_search: {e}")
        traceback.print_exc()

@bot.callback_query_handler(func=lambda call: call.data.startswith('accept_request_'))
def accept_chat_request(call):
    try:
        target_user_id = call.from_user.id
        requester_user_id = int(call.data.split('_')[2])
        
        pending_requester = storage.get_pending_request(target_user_id)
        if pending_requester != requester_user_id:
            bot.answer_callback_query(call.id, "❌ انتهت صلاحية الطلب!")
            return
        
        if storage.create_chat_pair(requester_user_id, target_user_id):
            storage.remove_pending_request(target_user_id)
            
            requester = storage.get_user(requester_user_id)
            target_user = storage.get_user(target_user_id)
            
            success_message = f"<b>✅ تم ربطك مع مستخدم بنجاح</b>\n\n<code>🎭 الاسم المستعار:</code> {target_user['alias']}\n<code>👤 الجنس:</code> {target_user['gender']}\n<code>📅 تاريخ الانضمام:</code> {target_user['join_date'].strftime('%Y-%m-%d')}\n\n💬 <i>يمكنك الآن إرسال الرسائل وسيتم توصيلها للطرف الآخر</i>\n\n🚪 <b>استخدم /leave لمغادرة المحادثة</b>"
            
            markup = types.InlineKeyboardMarkup()
            leave_btn = types.InlineKeyboardButton("🚪 مغادرة المحادثة", callback_data="leave_chat")
            markup.add(leave_btn)
            
            bot.send_message(requester_user_id, success_message, parse_mode='HTML', reply_markup=markup)
            
            requester_success_message = f"<b>✅ تم ربطك مع مستخدم بنجاح</b>\n\n<code>🎭 الاسم المستعار:</code> {requester['alias']}\n<code>👤 الجنس:</code> {requester['gender']}\n<code>📅 تاريخ الانضمام:</code> {requester['join_date'].strftime('%Y-%m-%d')}\n\n💬 <i>يمكنك الآن إرسال الرسائل وسيتم توصيلها للطرف الآخر</i>\n\n🚪 <b>استخدم /leave لمغادرة المحادثة</b>"
            
            bot.edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id, text=requester_success_message, parse_mode='HTML', reply_markup=markup)
        else:
            bot.answer_callback_query(call.id, "❌ حدث خطأ في الربط!")
        
    except Exception as e:
        print(f"Error in accept_chat_request: {e}")
        traceback.print_exc()

@bot.callback_query_handler(func=lambda call: call.data.startswith('reject_request_'))
def reject_chat_request(call):
    try:
        target_user_id = call.from_user.id
        requester_user_id = int(call.data.split('_')[2])
        
        storage.remove_pending_request(target_user_id)
        
        target_user = storage.get_user(target_user_id)
        bot.send_message(requester_user_id, f"❌ <b>تم رفض طلب المحادثة من قبل:</b> {target_user['alias']}", parse_mode='HTML')
        
        bot.edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id, text="❌ <b>تم رفض طلب المحادثة</b>", parse_mode='HTML')
        
    except Exception as e:
        print(f"Error in reject_chat_request: {e}")
        traceback.print_exc()

def start_general_chat(call):
    try:
        user_id = call.from_user.id
        
        if user_id in storage.chat_pairs:
            bot.answer_callback_query(call.id, "❌ أنت في محادثة خاصة! اترك المحادثة أولاً")
            return
        
        storage.add_to_general_chat(user_id)
        
        chat_message = "<b>💬 مرحباً في الدردشة العامة!</b>\n\n<i>يمكنك الآن إرسال رسائلك وسيتم عرضها للجميع باسمك المستعار.</i>\n\n🔄 <b>للرد على أي رسالة:</b>\n1. اسحب الرسالة لليسار\n2. اكتب ردك\n3. إرسال الرسالة\n\n<code>سيظهر ردك مرتبطاً بالرسالة الأصلية</code>\n\n🚪 <b>استخدم /leave أو زر الإغلاق للخروج</b>"
        
        markup = types.InlineKeyboardMarkup()
        close_btn = types.InlineKeyboardButton("🚪 إغلاق الدردشة العامة", callback_data="close_general_chat")
        markup.add(close_btn)
        
        bot.edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id, text=chat_message, parse_mode='HTML', reply_markup=markup)
            
    except Exception as e:
        print(f"Error in start_general_chat: {e}")
        traceback.print_exc()

def close_general_chat(call):
    try:
        user_id = call.from_user.id
        storage.remove_from_general_chat(user_id)
        
        bot.edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id, text="🚪 <b>تم إغلاق الدردشة العامة</b>", parse_mode='HTML')
        show_main_menu(call.message.chat.id, user_id, call.message.message_id)
        
    except Exception as e:
        print(f"Error in close_general_chat: {e}")
        traceback.print_exc()

def confirm_leave_chat(call):
    try:
        user_id = call.from_user.id
        
        if user_id not in storage.chat_pairs:
            bot.answer_callback_query(call.id, "❌ لست في محادثة حالياً!")
            return
        
        confirm_message = "<b>🚪 تأكيد المغادرة</b>\n\n⚠️ <i>هل أنت متأكد من أنك تريد مغادرة المحادثة؟</i>"
        
        markup = types.InlineKeyboardMarkup()
        confirm_btn = types.InlineKeyboardButton("✅ نعم، مغادرة", callback_data="confirm_leave")
        cancel_btn = types.InlineKeyboardButton("❌ إلغاء", callback_data="cancel_leave")
        markup.add(confirm_btn, cancel_btn)
        
        bot.edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id, text=confirm_message, parse_mode='HTML', reply_markup=markup)
        
    except Exception as e:
        print(f"Error in confirm_leave_chat: {e}")
        traceback.print_exc()

@bot.callback_query_handler(func=lambda call: call.data in ["confirm_leave", "cancel_leave", "cancel_search"])
def handle_leave_actions(call):
    try:
        user_id = call.from_user.id
        
        if call.data == "confirm_leave":
            partner_id = storage.break_chat_pair(user_id)
            
            if partner_id:
                user = storage.get_user(user_id)
                leave_notification = f"❌ <b>غادر المستخدم المحادثة:</b> {user['alias']}\n\n💬 <i>تم إنهاء المحادثة من الطرف الآخر</i>\n\n✨ <b>يمكنك الآن البحث عن شريك جديد</b>\n\n🚪 <b>استخدم /leave لمغادرة المحادثة</b>"
                
                markup = types.InlineKeyboardMarkup()
                leave_btn = types.InlineKeyboardButton("🚪 مغادرة المحادثة", callback_data="leave_chat")
                markup.add(leave_btn)
                
                bot.send_message(partner_id, leave_notification, parse_mode='HTML', reply_markup=markup)
                show_main_menu(partner_id, partner_id)
            
            success_message = "✅ <b>تم مغادرة المحادثة</b>\n\n✨ <b>يمكنك الآن البحث عن شريك جديد</b>"
            
            bot.edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id, text=success_message, parse_mode='HTML')
            show_main_menu(call.message.chat.id, user_id, call.message.message_id)
            
        elif call.data == "cancel_leave":
            show_main_menu(call.message.chat.id, user_id, call.message.message_id)
            
        elif call.data == "cancel_search":
            storage.remove_from_waiting(user_id)
            show_main_menu(call.message.chat.id, user_id, call.message.message_id)
            
    except Exception as e:
        print(f"Error in handle_leave_actions: {e}")
        traceback.print_exc()

@bot.callback_query_handler(func=lambda call: call.data == "show_rules")
def show_rules(call):
    try:
        rules_message = "<code>📋 قواعد البوت:</code>\n• ❌ ممنوع نشر الروابط\n• ❌ ممنوع الإساءة أو التنمر\n• ❌ ممنوع المحتوى غير الأخلاقي\n• ✅ الالتزام بالأدب والاحترام\n• 🔄 للرد على رسالة، اسحبها لليسار واكتب ردك\n\n<b>🔄 طريقة الرد على الرسائل:</b>\n1. اسحب الرسالة لليسار\n2. اكتب ردك\n3. إرسال الرسالة\n\n🚪 <b>استخدم /leave لمغادرة أي محادثة</b>"
        bot.send_message(call.message.chat.id, rules_message, parse_mode='HTML')
    except Exception as e:
        print(f"Error in show_rules: {e}")
        traceback.print_exc()

@bot.message_handler(func=lambda message: message.from_user.id in storage.chat_pairs, content_types=['text'])
def handle_private_chat_messages(message):
    try:
        user_id = message.from_user.id
        user = storage.get_user(user_id)
        
        if not user:
            return
        
        if user.get('banned'):
            bot.send_message(message.chat.id, "❌ <b>تم حظرك من استخدام البوت!</b>", parse_mode='HTML')
            return
        
        url_pattern = re.compile(r'http[s]?://(?:[a-zA-Z]|[0-9]|[$-_@.&+]|[!*\\(\\),]|(?:%[0-9a-fA-F][0-9a-fA-F]))+')
        if url_pattern.search(message.text):
            bot.send_message(message.chat.id, "❌ <b>ممنوع إرسال الروابط!</b>", parse_mode='HTML')
            return
        
        if storage.check_banned_words(message.text):
            bot.send_message(message.chat.id, "❌ <b>الرسالة تحتوي على كلمات محظورة!</b>", parse_mode='HTML')
            return
        
        if storage.send_message_to_partner(user_id, message.text):
            bot.send_message(message.chat.id, "✅ <b>تم إرسال الرسالة</b>", parse_mode='HTML')
        else:
            bot.send_message(message.chat.id, "❌ <b>فشل في إرسال الرسالة!</b>", parse_mode='HTML')
            
    except Exception as e:
        print(f"Error in handle_private_chat_messages: {e}")
        traceback.print_exc()

@bot.message_handler(func=lambda message: storage.is_in_general_chat(message.from_user.id), content_types=['text'])
def handle_general_chat_messages(message):
    try:
        user_id = message.from_user.id
        
        if message.text.startswith('/'):
            return
        
        user = storage.get_user(user_id)
        
        if not user or not user.get('registered'):
            bot.send_message(message.chat.id, "❌ <b>يجب التسجيل أولاً!</b>\n🚀 أرسل /start للبدء", parse_mode='HTML')
            return
        
        if user.get('banned'):
            bot.send_message(message.chat.id, "❌ <b>تم حظرك من استخدام البوت!</b>", parse_mode='HTML')
            return
        
        url_pattern = re.compile(r'http[s]?://(?:[a-zA-Z]|[0-9]|[$-_@.&+]|[!*\\(\\),]|(?:%[0-9a-fA-F][0-9a-fA-F]))+')
        if url_pattern.search(message.text):
            bot.send_message(message.chat.id, "❌ <b>ممنوع إرسال الروابط!</b>", parse_mode='HTML')
            return
        
        if storage.check_banned_words(message.text):
            bot.send_message(message.chat.id, "❌ <b>الرسالة تحتوي على كلمات محظورة!</b>", parse_mode='HTML')
            return
        
        broadcast_general_message(user_id, user['alias'], user['gender'], message.text)
        
    except Exception as e:
        print(f"Error in handle_general_chat_messages: {e}")
        traceback.print_exc()

def broadcast_general_message(sender_id, alias, gender, text):
    try:
        users = storage.get_general_chat_users()
        gender_emoji = "👨" if gender == "ذكر" else "👩"
        
        message_format = f"<blockquote>👤 {gender_emoji} {alias}</blockquote>\n\n{text}"
        
        for user_id in users:
            if user_id != sender_id:
                try:
                    bot.send_message(user_id, message_format, parse_mode='HTML')
                except Exception as e:
                    print(f"Error sending to {user_id}: {e}")
        
        bot.send_message(sender_id, "✅ <b>تم إرسال رسالتك للدردشة العامة</b>", parse_mode='HTML')
            
    except Exception as e:
        print(f"Error in broadcast_general_message: {e}")
        traceback.print_exc()

def admin_panel(message):
    try:
        user_id = message.from_user.id
        if user_id not in ADMIN_IDS:
            bot.send_message(message.chat.id, "❌ <b>غير مصرح لك!</b>", parse_mode='HTML')
            return
        
        admin_message = "<b>👑 لوحة المشرفين</b>\n\n<code>اختر الإجراء المطلوب:</code>"
        
        markup = types.InlineKeyboardMarkup(row_width=2)
        btn1 = types.InlineKeyboardButton("🚫 حظر كلمة", callback_data="admin_ban_word")
        btn2 = types.InlineKeyboardButton("✅ إلغاء حظر كلمة", callback_data="admin_unban_word")
        btn3 = types.InlineKeyboardButton("🔨 حظر مستخدم", callback_data="admin_ban_user")
        btn4 = types.InlineKeyboardButton("📢 إذاعة", callback_data="admin_broadcast")
        btn5 = types.InlineKeyboardButton("📊 إحصائيات", callback_data="admin_stats")
        btn6 = types.InlineKeyboardButton("🔗 إذاعة برابط", callback_data="admin_broadcast_link")
        btn7 = types.InlineKeyboardButton("📋 الكلمات المحظورة", callback_data="admin_banned_words")
        btn8 = types.InlineKeyboardButton("💬 العودة للدردشة", callback_data="back_to_chat")
        
        markup.add(btn1, btn2, btn3, btn4)
        markup.add(btn5, btn6, btn7)
        markup.add(btn8)
        
        bot.send_message(message.chat.id, admin_message, parse_mode='HTML', reply_markup=markup)
    except Exception as e:
        print(f"Error in admin_panel: {e}")
        traceback.print_exc()

@bot.message_handler(commands=['admin'])
def admin_command(message):
    admin_panel(message)

@bot.callback_query_handler(func=lambda call: call.data.startswith('admin_'))
def handle_admin_actions(call):
    try:
        user_id = call.from_user.id
        if user_id not in ADMIN_IDS:
            return
        
        action = call.data
        
        if action == "admin_ban_word":
            msg = bot.send_message(call.message.chat.id, "✍️ <b>أدخل الكلمة المحظورة:</b>", parse_mode='HTML')
            bot.register_next_step_handler(msg, process_ban_word)
        elif action == "admin_unban_word":
            show_banned_words(call.message)
        elif action == "admin_ban_user":
            msg = bot.send_message(call.message.chat.id, "✍️ <b>أدخل الاسم المستعار للمستخدم:</b>", parse_mode='HTML')
            bot.register_next_step_handler(msg, process_ban_user)
        elif action == "admin_broadcast":
            msg = bot.send_message(call.message.chat.id, "✍️ <b>أدخل نص الإذاعة:</b>", parse_mode='HTML')
            bot.register_next_step_handler(msg, process_broadcast)
        elif action == "admin_broadcast_link":
            msg = bot.send_message(call.message.chat.id, "✍️ <b>أدخل نص الإذاعة:</b>", parse_mode='HTML')
            bot.register_next_step_handler(msg, process_broadcast_link_step1)
        elif action == "admin_stats":
            show_stats(call.message)
        elif action == "admin_banned_words":
            show_banned_words_list(call.message)
    except Exception as e:
        print(f"Error in handle_admin_actions: {e}")
        traceback.print_exc()

def show_banned_words(message):
    try:
        banned_words = storage.get_banned_words()
        if not banned_words:
            bot.send_message(message.chat.id, "📝 <b>لا توجد كلمات محظورة حالياً</b>", parse_mode='HTML')
            return
        
        words_text = "\n".join([f"• <code>{word}</code>" for word in banned_words])
        message_text = f"<b>📋 الكلمات المحظورة:</b>\n\n{words_text}\n\n✍️ <b>أدخل الكلمة التي تريد إلغاء حظرها:</b>"
        
        msg = bot.send_message(message.chat.id, message_text, parse_mode='HTML')
        bot.register_next_step_handler(msg, process_unban_word)
    except Exception as e:
        print(f"Error in show_banned_words: {e}")
        traceback.print_exc()

def show_banned_words_list(message):
    try:
        banned_words = storage.get_banned_words()
        if not banned_words:
            bot.send_message(message.chat.id, "📝 <b>لا توجد كلمات محظورة حالياً</b>", parse_mode='HTML')
            return
        
        words_text = "\n".join([f"• <code>{word}</code>" for word in banned_words])
        message_text = f"<b>📋 الكلمات المحظورة ({len(banned_words)}):</b>\n\n{words_text}"
        
        bot.send_message(message.chat.id, message_text, parse_mode='HTML')
    except Exception as e:
        print(f"Error in show_banned_words_list: {e}")
        traceback.print_exc()

def process_unban_word(message):
    try:
        word = message.text.strip().lower()
        if storage.remove_banned_word(word):
            bot.send_message(message.chat.id, f"✅ <b>تم إلغاء حظر الكلمة:</b> <code>{word}</code>", parse_mode='HTML')
        else:
            bot.send_message(message.chat.id, "❌ <b>الكلمة غير موجودة في القائمة المحظورة!</b>", parse_mode='HTML')
    except Exception as e:
        print(f"Error in process_unban_word: {e}")
        traceback.print_exc()

def process_ban_word(message):
    try:
        word = message.text.strip().lower()
        if storage.add_banned_word(word):
            bot.send_message(message.chat.id, f"✅ <b>تم حظر الكلمة:</b> <code>{word}</code>", parse_mode='HTML')
        else:
            bot.send_message(message.chat.id, "❌ <b>الكلمة محظورة مسبقاً!</b>", parse_mode='HTML')
    except Exception as e:
        print(f"Error in process_ban_word: {e}")
        traceback.print_exc()

def process_ban_user(message):
    try:
        alias = message.text.strip()
        storage.ban_user(alias)
        bot.send_message(message.chat.id, f"✅ <b>تم حظر المستخدم:</b> <code>{alias}</code>", parse_mode='HTML')
    except Exception as e:
        print(f"Error in process_ban_user: {e}")
        traceback.print_exc()

def process_broadcast(message):
    try:
        users = storage.get_all_users()
        success = 0
        fail = 0
        
        for user_id in users:
            try:
                bot.send_message(user_id, f"<b>📢 إشعار من الإدارة:</b>\n\n{message.text}", parse_mode='HTML')
                success += 1
            except:
                fail += 1
        
        bot.send_message(message.chat.id, f"✅ <b>تم إرسال الإذاعة:</b>\n\n• ✅ نجح: {success}\n• ❌ فشل: {fail}", parse_mode='HTML')
    except Exception as e:
        print(f"Error in process_broadcast: {e}")
        traceback.print_exc()

def process_broadcast_link_step1(message):
    try:
        broadcast_text = message.text
        msg = bot.send_message(message.chat.id, "🔗 <b>أدخل الرابط:</b>", parse_mode='HTML')
        bot.register_next_step_handler(msg, process_broadcast_link_step2, broadcast_text)
    except Exception as e:
        print(f"Error in process_broadcast_link_step1: {e}")
        traceback.print_exc()

def process_broadcast_link_step2(message, broadcast_text):
    try:
        link = message.text
        users = storage.get_all_users()
        success = 0
        fail = 0
        
        markup = types.InlineKeyboardMarkup()
        link_btn = types.InlineKeyboardButton("🔗 انقر هنا", url=link)
        markup.add(link_btn)
        
        for user_id in users:
            try:
                bot.send_message(user_id, f"<b>📢 إشعار من الإدارة:</b>\n\n{broadcast_text}", parse_mode='HTML', reply_markup=markup)
                success += 1
            except:
                fail += 1
        
        bot.send_message(message.chat.id, f"✅ <b>تم إرسال الإذاعة:</b>\n\n• ✅ نجح: {success}\n• ❌ فشل: {fail}", parse_mode='HTML')
    except Exception as e:
        print(f"Error in process_broadcast_link_step2: {e}")
        traceback.print_exc()

@bot.callback_query_handler(func=lambda call: call.data == "back_to_chat")
def back_to_chat(call):
    try:
        user_id = call.from_user.id
        show_main_menu(call.message.chat.id, user_id, call.message.message_id)
    except Exception as e:
        print(f"Error in back_to_chat: {e}")
        traceback.print_exc()

# نظام الدعم والمساعدة
@bot.message_handler(commands=['help'])
def help_command(message):
    try:
        user_id = message.from_user.id
        user = storage.get_user(user_id)
        
        if not user:
            bot.send_message(message.chat.id, "❌ <b>يجب التسجيل أولاً!</b>\n🚀 أرسل /start للبدء", parse_mode='HTML')
            return
        
        help_message = "🆘 <b>مركز المساعدة والدعم</b>\n\n📝 <i>أرسل رسالتك وسيتم توصيلها لفريق الدعم</i>\n\n💬 <b>يمكنك كتابة أي استفسار أو مشكلة تواجهها وسنقوم بالرد عليك قريباً</b>"
        
        msg = bot.send_message(message.chat.id, help_message, parse_mode='HTML')
        bot.register_next_step_handler(msg, process_help_message)
        
    except Exception as e:
        print(f"Error in help_command: {e}")
        traceback.print_exc()

def process_help_message(message):
    try:
        user_id = message.from_user.id
        user = storage.get_user(user_id)
        
        if not user:
            return
        
        # التحقق من أن الرسالة نصية وليست أمراً
        if message.text.startswith('/'):
            bot.send_message(message.chat.id, "❌ <b>لا يمكن استخدام الأوامر هنا!</b>\n🆘 أرسل /help للمساعدة", parse_mode='HTML')
            return
        
        help_text = message.text
        
        # عرض تأكيد الإرسال للمستخدم
        confirm_message = f"📨 <b>تأكيد إرسال الرسالة للدعم</b>\n\n<code>📝 رسالتك:</code>\n{help_text}\n\n⚠️ <i>هل تريد إرسال هذه الرسالة لفريق الدعم؟</i>"
        
        markup = types.InlineKeyboardMarkup()
        confirm_btn = types.InlineKeyboardButton("✅ تأكيد الإرسال", callback_data=f"confirm_help_{user_id}")
        cancel_btn = types.InlineKeyboardButton("❌ إلغاء", callback_data="cancel_help")
        markup.add(confirm_btn, cancel_btn)
        
        bot.send_message(message.chat.id, confirm_message, parse_mode='HTML', reply_markup=markup)
        
        # حفظ الرسالة مؤقتاً
        if not hasattr(storage, 'pending_help_messages'):
            storage.pending_help_messages = {}
        storage.pending_help_messages[user_id] = help_text
        
    except Exception as e:
        print(f"Error in process_help_message: {e}")
        traceback.print_exc()

@bot.callback_query_handler(func=lambda call: call.data.startswith('confirm_help_'))
def confirm_help_message(call):
    try:
        user_id = int(call.data.split('_')[2])
        requester_user_id = call.from_user.id
        
        if user_id != requester_user_id:
            bot.answer_callback_query(call.id, "❌ هذه الرسالة ليست لك!")
            return
        
        if not hasattr(storage, 'pending_help_messages') or user_id not in storage.pending_help_messages:
            bot.answer_callback_query(call.id, "❌ انتهت صلاحية الرسالة!")
            return
        
        help_text = storage.pending_help_messages[user_id]
        user = storage.get_user(user_id)
        
        # إرسال الرسالة للمشرفين
        admin_message = f"🆘 <b>رسالة دعم جديدة</b>\n\n<code>👤 المستخدم:</code> {user['alias']}\n<code>🆔 ID:</code> {user_id}\n<code>👤 الجنس:</code> {user['gender']}\n<code>📅 تاريخ الانضمام:</code> {user['join_date'].strftime('%Y-%m-%d %H:%M')}\n\n<code>📝 الرسالة:</code>\n{help_text}"
        
        markup = types.InlineKeyboardMarkup()
        reply_btn = types.InlineKeyboardButton("↩️ الرد على المستخدم", callback_data=f"reply_help_{user_id}")
        mark_as_done_btn = types.InlineKeyboardButton("✅ تمت المعالجة", callback_data=f"done_help_{user_id}")
        markup.add(reply_btn, mark_as_done_btn)
        
        # إرسال لجميع المشرفين
        for admin_id in ADMIN_IDS:
            try:
                bot.send_message(admin_id, admin_message, parse_mode='HTML', reply_markup=markup)
            except Exception as e:
                print(f"Error sending to admin {admin_id}: {e}")
        
        # تأكيد للمستخدم
        bot.edit_message_text(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            text="✅ <b>تم إرسال رسالتك لفريق الدعم بنجاح</b>\n\n📨 <i>سيتم الرد عليك في أقرب وقت</i>",
            parse_mode='HTML'
        )
        
        # حذف الرسالة المؤقتة
        del storage.pending_help_messages[user_id]
        
    except Exception as e:
        print(f"Error in confirm_help_message: {e}")
        traceback.print_exc()

@bot.callback_query_handler(func=lambda call: call.data == "cancel_help")
def cancel_help_message(call):
    try:
        user_id = call.from_user.id
        
        # حذف الرسالة المؤقتة
        if hasattr(storage, 'pending_help_messages') and user_id in storage.pending_help_messages:
            del storage.pending_help_messages[user_id]
        
        bot.edit_message_text(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            text="❌ <b>تم إلغاء إرسال الرسالة</b>",
            parse_mode='HTML'
        )
        
    except Exception as e:
        print(f"Error in cancel_help_message: {e}")
        traceback.print_exc()

@bot.callback_query_handler(func=lambda call: call.data.startswith('reply_help_'))
def reply_to_help_message(call):
    try:
        admin_id = call.from_user.id
        if admin_id not in ADMIN_IDS:
            bot.answer_callback_query(call.id, "❌ غير مصرح لك!")
            return
        
        target_user_id = int(call.data.split('_')[2])
        target_user = storage.get_user(target_user_id)
        
        if not target_user:
            bot.answer_callback_query(call.id, "❌ المستخدم غير موجود!")
            return
        
        msg = bot.send_message(call.message.chat.id, f"✍️ <b>أدخل ردك للمستخدم:</b> {target_user['alias']}", parse_mode='HTML')
        bot.register_next_step_handler(msg, process_admin_reply, target_user_id, call.message.message_id)
        
    except Exception as e:
        print(f"Error in reply_to_help_message: {e}")
        traceback.print_exc()

def process_admin_reply(message, target_user_id, original_message_id):
    try:
        admin_id = message.from_user.id
        if admin_id not in ADMIN_IDS:
            return
        
        reply_text = message.text
        target_user = storage.get_user(target_user_id)
        admin_user = storage.get_user(admin_id)
        
        if not target_user:
            bot.send_message(message.chat.id, "❌ <b>المستخدم غير موجود!</b>", parse_mode='HTML')
            return
        
        # إرسال الرد للمستخدم
        user_message = f"📨 <b>رد من الدعم</b>\n\n<code>💬 الرسالة:</code>\n{reply_text}\n\n⚡ <i>شكراً لاستخدامك خدماتنا</i>"
        
        try:
            bot.send_message(target_user_id, user_message, parse_mode='HTML')
            
            # تأكيد للإداري
            bot.send_message(admin_id, f"✅ <b>تم إرسال الرد للمستخدم:</b> {target_user['alias']}", parse_mode='HTML')
            
            # تحديث الرسالة الأصلية
            try:
                bot.edit_message_text(
                    chat_id=admin_id,
                    message_id=original_message_id,
                    text=f"🆘 <b>رسالة دعم - تم الرد</b>\n\n<code>👤 المستخدم:</code> {target_user['alias']}\n<code>🆔 ID:</code> {target_user_id}\n\n<code>📝 الرد المرسل:</code>\n{reply_text}",
                    parse_mode='HTML'
                )
            except:
                pass
                
        except Exception as e:
            bot.send_message(admin_id, f"❌ <b>فشل في إرسال الرد للمستخدم!</b>\n\n<code>السبب:</code> {str(e)}", parse_mode='HTML')
        
    except Exception as e:
        print(f"Error in process_admin_reply: {e}")
        traceback.print_exc()

@bot.callback_query_handler(func=lambda call: call.data.startswith('done_help_'))
def mark_help_as_done(call):
    try:
        admin_id = call.from_user.id
        if admin_id not in ADMIN_IDS:
            bot.answer_callback_query(call.id, "❌ غير مصرح لك!")
            return
        
        target_user_id = int(call.data.split('_')[2])
        target_user = storage.get_user(target_user_id)
        
        if not target_user:
            bot.answer_callback_query(call.id, "❌ المستخدم غير موجود!")
            return
        
        # تحديث الرسالة
        bot.edit_message_text(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            text=f"✅ <b>رسالة دعم - تمت المعالجة</b>\n\n<code>👤 المستخدم:</code> {target_user['alias']}\n<code>🆔 ID:</code> {target_user_id}\n\n<code>🕒 وقت المعالجة:</code> {datetime.now().strftime('%Y-%m-%d %H:%M')}",
            parse_mode='HTML'
        )
        
        bot.answer_callback_query(call.id, "✅ تم标记为已处理")
        
    except Exception as e:
        print(f"Error in mark_help_as_done: {e}")
        traceback.print_exc()

def auto_restart():
    while True:
        try:
            print("🚀 البوت يعمل...")
            print("💾 التخزين المؤقت: سيتم فقدان جميع البيانات عند إعادة التشغيل")
            bot.infinity_polling()
        except Exception as e:
            print(f"❌ حدث خطأ: {e}")
            print("🔄 إعادة تشغيل البوت خلال 5 ثواني...")
            traceback.print_exc()
            time.sleep(5)
            print("🔄 إعادة التشغيل...")
            global storage
            storage = TemporaryStorage()






def show_stats(message):
    try:
        total_users, male_users, female_users, total_messages, total_waiting, active_chats, general_chat_count = storage.get_stats()
        
        stats_message = f"""
<b>📊 إحصائيات البوت:</b>

<code>👥 إجمالي المستخدمين:</code> {total_users}
<code>👨 المستخدمين الذكور:</code> {male_users}
<code>👩 المستخدمين الإناث:</code> {female_users}
<code>💬 إجمالي الرسائل:</code> {total_messages}
<code>🚫 الكلمات المحظورة:</code> {len(storage.get_banned_words())}
<code>💬 المحادثات النشطة:</code> {active_chats}
<code>🔍 في قائمة الانتظار:</code> {total_waiting}
<code>💬 في الدردشة العامة:</code> {general_chat_count}

<i>🕒 آخر تحديث: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</i>
"""
        
        bot.send_message(message.chat.id, stats_message, parse_mode='HTML')
    except Exception as e:
        print(f"Error in show_stats: {e}")
        traceback.print_exc()

# باقي الكود يبقى كما هو...

@bot.callback_query_handler(func=lambda call: call.data.startswith('admin_'))
def handle_admin_actions(call):
    try:
        user_id = call.from_user.id
        if user_id not in ADMIN_IDS:
            return
        
        action = call.data
        
        if action == "admin_ban_word":
            msg = bot.send_message(call.message.chat.id, "✍️ <b>أدخل الكلمة المحظورة:</b>", parse_mode='HTML')
            bot.register_next_step_handler(msg, process_ban_word)
        elif action == "admin_unban_word":
            show_banned_words(call.message)
        elif action == "admin_ban_user":
            msg = bot.send_message(call.message.chat.id, "✍️ <b>أدخل الاسم المستعار للمستخدم:</b>", parse_mode='HTML')
            bot.register_next_step_handler(msg, process_ban_user)
        elif action == "admin_broadcast":
            msg = bot.send_message(call.message.chat.id, "✍️ <b>أدخل نص الإذاعة:</b>", parse_mode='HTML')
            bot.register_next_step_handler(msg, process_broadcast)
        elif action == "admin_broadcast_link":
            msg = bot.send_message(call.message.chat.id, "✍️ <b>أدخل نص الإذاعة:</b>", parse_mode='HTML')
            bot.register_next_step_handler(msg, process_broadcast_link_step1)
        elif action == "admin_stats":
            show_stats(call.message)  # تم إصلاح هذه الدالة
        elif action == "admin_banned_words":
            show_banned_words_list(call.message)
    except Exception as e:
        print(f"Error in handle_admin_actions: {e}")
        traceback.print_exc()

# باقي الكود يبقى كما هو...

def auto_restart():
    while True:
        try:
            print("🚀 البوت يعمل...")
            print("💾 التخزين المؤقت: سيتم فقدان جميع البيانات عند إعادة التشغيل")
            bot.infinity_polling()
        except Exception as e:
            print(f"❌ حدث خطأ: {e}")
            print("🔄 إعادة تشغيل البوت خلال 5 ثواني...")
            traceback.print_exc()
            time.sleep(5)
            print("🔄 إعادة التشغيل...")
            global storage
            storage = TemporaryStorage()

if __name__ == "__main__":
    auto_restart()