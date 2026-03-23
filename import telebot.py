import telebot
import re  # <--- ДӘЛ ОСЫ СӨЗДІ ҚОСЫҢЫЗ
import google.generativeai as genai
import pandas as pd
import os
import matplotlib.pyplot as plt
from io import BytesIO
from PIL import Image
from datetime import datetime
from keep_alive import keep_alive

# ==========================================
# 1. БАПТАУЛАР (ӨЗГЕРТІҢІЗ)
# ==========================================
# 1. Баптаулар

TELEGRAM_TOKEN = '8343998106:AAEwoO3BpmDnPfc3XaNzZ7Vi9_omecUFIGY'
GEMINI_API_KEY = 'AIzaSyB0arnWmIL1mVsONMCgM-3nQYQCwWmkvG4'
TEACHER_ID = 6875271951  # Сіздің Telegram ID-іңіз (мысалы, @userinfobot-тан біліңіз)
# ==========================================

bot = telebot.TeleBot(TELEGRAM_TOKEN)
genai.configure(api_key=GEMINI_API_KEY)
model = genai.GenerativeModel('gemini-2.5-flash') # Жаңа модель

user_data = {}
EXCEL_FILE = 'Oqushylar_Baga.xlsx'

# Excel файлын жасау (егер жоқ болса)
if not os.path.exists(EXCEL_FILE):
    df = pd.DataFrame(columns=['Уақыты', 'Аты-жөні', 'Сыныбы', 'Баға', 'ЖИ жауабы'])
    df.to_excel(EXCEL_FILE, index=False)

# --- Формулаларды суретке айналдыру функциясы ---
def latex_to_image(latex_text, filename):
    try:
        # Суреттің фоны мен өлшемін баптау
        fig = plt.figure(figsize=(6, 2), dpi=150)
        ax = fig.add_subplot(111)
        ax.axis('off') # Өсті алып тастау
        
        # LaTeX мәтінін суреттің ортасына қою
        # $ белгілері LaTeX формуласының басы мен соңын білдіреді
        ax.text(0.5, 0.5, f"${latex_text}$", size=20, ha='center', va='center', color='black')
        
        # Суретті жадыда сақтау
        img_buffer = BytesIO()
        plt.savefig(img_buffer, format='png', bbox_inches='tight', pad_inches=0.1)
        img_buffer.seek(0)
        plt.close(fig)
        return img_buffer
    except Exception as e:
        print(f"Формула суретін жасауда қате: {e}")
        return None

# --- Ботты бастау ---
@bot.message_handler(commands=['start'])
def send_welcome(message):
    bot.reply_to(message, "Сәлем! Мен физика пәнінің мұғалімі Әбілхайыр ағайың боламын 🤖\n\nАлдымен толық аты-жөніңізді жазыңыз:")
    user_data[message.chat.id] = {'step': 'name'}

# --- Хабарламаларды қабылдау ---
@bot.message_handler(content_types=['text'])
def handle_text(message):
    chat_id = message.chat.id
    if chat_id not in user_data:
        send_welcome(message)
        return

    step = user_data[chat_id].get('step')

    if step == 'name':
        user_data[chat_id]['name'] = message.text
        bot.send_message(chat_id, "Керемет! Енді нешінші сыныпта оқитыныңызды жазыңыз (мысалы: 9А):")
        user_data[chat_id]['step'] = 'class'

    elif step == 'class':
        user_data[chat_id]['class'] = message.text
        bot.send_message(chat_id, "Жақсы! Енді шығарған есебіңіздің суретін (фото) жіберіңіз 📸.")
        user_data[chat_id]['step'] = 'photo'

# --- МҰҒАЛІМ ҮШІН ЖУРНАЛДЫ АЛУ КОМАНДАСЫ ---
@bot.message_handler(commands=['jurnal'])
def send_jurnal(message):
    if message.chat.id == TEACHER_ID:
        if os.path.exists(EXCEL_FILE):
            with open(EXCEL_FILE, 'rb') as f:
                bot.send_document(TEACHER_ID, f, caption=f"{datetime.now().strftime('%Y-%m-%d')} күнгі журнал.")
        else:
            bot.send_message(TEACHER_ID, "Журнал файлы әлі жасалмаған.")
    else:
        bot.send_message(message.chat.id, "Бұл команда тек мұғалімге арналған.")

# --- Суретті қабылдау және тексеру ---
@bot.message_handler(content_types=['photo'])
def handle_photo(message):
    chat_id = message.chat.id
    if chat_id not in user_data or user_data[chat_id].get('step') != 'photo':
        bot.send_message(chat_id, "Алдымен аты-жөніңіз бен сыныбыңызды жазыңыз. /start басыңыз.")
        return

    bot.send_message(chat_id, "Сурет қабылданды! Есепті тексеріп жатырмын, кішкене күте тұрыңыз... ⏳")

    try:
        file_info = bot.get_file(message.photo[-1].file_id)
        downloaded_file = bot.download_file(file_info.file_path)
        image = Image.open(BytesIO(downloaded_file))

       # Жасанды интеллектке (Gemini) арналған нұсқаулық (Промпт)
        prompt = """
        Сен мектептегі физика пәнінің тәжірибелі әрі мейірімді мұғалімісің. 
        Мына суретте оқушының шығарған есебі берілген. 
        1. Есептің шығарылу жолын мұқият тексер.
        2. Формулаларды өте әдемі, түсінікті етіп жаз. Тырнақшаларды (`) қолданба! Кәдімгі математикалық таңбаларды (мысалы: E = mv²/2, v = 4 м/с, 4² = 16) қолданып, абзацпен реттеп жаз.
        3. Егер қате болса, түсіндіріп, дұрыс жолын көрсет.
        4. Егер дұрыс болса, оқушыны мақта.
        5. Бағасын қой (мысалы: Баға: 10/10).
        Жауапты қысқа, нақты, оқушыға түсінікті етіп қазақ тілінде бер.
        """

        response = model.generate_content([prompt, image])
        ai_reply = response.text
        
# Бағаны кез келген форматта (бас/кіші әріп, жұлдызшалар) тауып алу үшін:
        grade_match = re.search(r'(?i)БАҒА[^\d]*(\d+)', ai_reply)
        grade = grade_match.group(1) if grade_match else "N/A"
        
        latex_formulas = re.findall(r'\$(.*?)\$', ai_reply)
        
        bot.send_message(chat_id, ai_reply)
        
        if latex_formulas:
            for i, formula in enumerate(latex_formulas):
                img_buffer = latex_to_image(formula, f"formula_{i}.png")
                if img_buffer:
                    bot.send_photo(chat_id, img_buffer, caption=f"Формула {i+1}")

        save_to_excel(
            name=user_data[chat_id]['name'],
            student_class=user_data[chat_id]['class'],
            grade=grade,
            feedback=ai_reply
        )

        bot.send_message(chat_id, "Нәтижеңіз сақталды. Тағы есеп тексерту үшін /start командасын басыңыз.")
        user_data.pop(chat_id)

    except Exception as e:
        bot.send_message(chat_id, f"Кешіріңіз, қате кетті: {e}")

# --- Excel-ге сақтау функциясы ---
def save_to_excel(name, student_class, grade, feedback):
    df = pd.read_excel(EXCEL_FILE)
    
    # Бағаны "9/10" форматында жасау (егер 10/9 қылғыңыз келсе, f"10/{grade}" деп жазыңыз)
    formatted_grade = f"{grade}/10" if grade.isdigit() else grade

    new_data = pd.DataFrame({
        'Уақыты': [datetime.now().strftime("%Y-%m-%d %H:%M:%S")],
        'Аты-жөні': [name],
        'Сыныбы': [student_class],
        'Баға': [formatted_grade],  # Жаңа бағана атауы
        'ЖИ жауабы': [feedback]     # Жаңа бағана атауы
    })
    df = pd.concat([df, new_data], ignore_index=True)
    df.to_excel(EXCEL_FILE, index=False)

print("Бот іске қосылды...")
keep_alive()
bot.polling(none_stop=True)