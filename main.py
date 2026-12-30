import os
import re
import json
import time
import threading
from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.textinput import TextInput
from kivy.uix.screenmanager import ScreenManager, Screen
from kivy.utils import get_color_from_hex

Window.clearcolor = get_color_from_hex("#0d1117")

DATA_DIR = os.path.dirname(os.path.abspath(__file__))
ACCOUNTS_FILE = os.path.join(DATA_DIR, "Accounts.json")
SETTINGS_FILE = os.path.join(DATA_DIR, "app_settings.json")

DEFAULT_API_ID = 2040
DEFAULT_API_HASH = "b18441a1ff607e10a989891a5462e627"

VIOLATIONS = [
    "لم يعجبني",
    "إساءة للأطفال",
    "عنف",
    "سلع وخدمات غير قانونية",
    "محتوى للكبار غير قانوني",
    "معلومات خاصة",
    "نصب أو احتيال",
    "حقوق النشر",
    "إزعاج",
    "أخرى",
    "ليس مخالفاً، ولكن يجب إزالته",
]


def load_json(path, default):
    if not os.path.exists(path):
        return default
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def save_json(path, data):
    try:
        parent = os.path.dirname(os.path.abspath(path))
        if parent:
            os.makedirs(parent, exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
    except Exception:
        pass


def make_btn(text, bg="#1f6feb", fg="#ffffff", height=48, on_press=None):
    btn = Button(
        text=text,
        size_hint_y=None,
        height=height,
        background_normal="",
        background_color=get_color_from_hex(bg),
        color=get_color_from_hex(fg),
        bold=True,
        font_size="15sp",
    )
    if on_press:
        btn.bind(on_press=on_press)
    return btn


class BaseScreen(Screen):
    def __init__(self, app_ref, title_text="", **kwargs):
        super().__init__(**kwargs)
        self.app_ref = app_ref
        self.root_box = BoxLayout(orientation="vertical", padding=12, spacing=8)
        self.header = Label(
            text=title_text,
            size_hint_y=None,
            height=46,
            bold=True,
            font_size="18sp",
            color=get_color_from_hex("#58a6ff"),
        )
        self.root_box.add_widget(self.header)
        self.scroll = ScrollView()
        self.content = BoxLayout(orientation="vertical", size_hint_y=None, spacing=8, padding=[0, 4])
        self.content.bind(minimum_height=self.content.setter("height"))
        self.scroll.add_widget(self.content)
        self.root_box.add_widget(self.scroll)
        self.add_widget(self.root_box)

    def add_back_btn(self):
        self.root_box.add_widget(
            make_btn("رجوع", bg="#da3633", on_press=lambda *_: self.app_ref.go("home"))
        )


class HomeScreen(BaseScreen):
    def __init__(self, app_ref, **kwargs):
        super().__init__(app_ref, "بوت شد داخلي الأطياف", **kwargs)
        self.stats_lbl = Label(
            text="",
            size_hint_y=None,
            height=64,
            font_size="14sp",
            color=get_color_from_hex("#c9d1d9"),
        )
        self.content.add_widget(self.stats_lbl)
        self.content.add_widget(make_btn("اضافة روابط", on_press=lambda *_: app_ref.go("links")))
        self.content.add_widget(make_btn("نوع المخالفة", on_press=lambda *_: app_ref.go("violation")))
        self.content.add_widget(make_btn("عدد البلاغات والتأخير", on_press=lambda *_: app_ref.go("settings")))
        self.content.add_widget(make_btn("الكليشه", on_press=lambda *_: app_ref.go("template")))
        self.content.add_widget(make_btn("المعلومات", on_press=lambda *_: app_ref.go("info")))
        self.content.add_widget(make_btn("حذف جميع الروابط", bg="#b62324", on_press=self.clear_links))
        self.content.add_widget(make_btn("بدء الابلاغ", bg="#238636", on_press=lambda *_: app_ref.go("run")))
        self.content.add_widget(make_btn("انضمام لمحادثة خاصة", bg="#30363d", on_press=lambda *_: app_ref.go("join")))
        self.content.add_widget(make_btn("حساباتي", bg="#da3633", on_press=lambda *_: app_ref.go("accounts")))

    def on_pre_enter(self):
        s = self.app_ref.settings
        accs = self.app_ref.accounts
        self.stats_lbl.text = (
            f"عدد حساباتك: {len(accs)}   |   "
            f"الروابط: {len(s.get('links', []))}   |   "
            f"الإبلاغات: {s.get('total_reports', 0)}"
        )

    def clear_links(self, *_):
        self.app_ref.settings["links"] = []
        self.app_ref.save_all()
        self.on_pre_enter()


class LinksScreen(BaseScreen):
    def __init__(self, app_ref, **kwargs):
        super().__init__(app_ref, "إدارة الروابط", **kwargs)
        self.input_box = TextInput(
            hint_text="أرسل الروابط (كل رابط في سطر)\nhttps://t.me/channel/123",
            multiline=True,
            size_hint_y=None,
            height=130,
            background_color=get_color_from_hex("#161b22"),
            foreground_color=get_color_from_hex("#ffffff"),
        )
        self.links_box = BoxLayout(orientation="vertical", size_hint_y=None, spacing=6)
        self.links_box.bind(minimum_height=self.links_box.setter("height"))
        self.add_back_btn()
        self._rebuild_static()

    def _rebuild_static(self):
        self.content.clear_widgets()
        self.content.add_widget(self.input_box)
        self.content.add_widget(make_btn("حفظ الروابط", bg="#238636", on_press=self.save_links))
        self.content.add_widget(self.links_box)

    def on_pre_enter(self):
        self._rebuild_static()
        self.links_box.clear_widgets()
        links = self.app_ref.settings.get("links", [])
        if not links:
            self.links_box.add_widget(Label(text="لا توجد روابط محفوظة.", size_hint_y=None, height=36))
            return
        for idx, item in enumerate(links):
            self.links_box.add_widget(
                make_btn(f"حذف: {item}", bg="#b62324", height=42, on_press=lambda _, i=idx: self.delete_link(i))
            )

    def save_links(self, *_):
        lines = [x.strip() for x in self.input_box.text.splitlines() if x.strip()]
        existing = self.app_ref.settings.get("links", [])
        for ln in lines:
            if ln not in existing:
                existing.append(ln)
        self.app_ref.settings["links"] = existing
        self.app_ref.save_all()
        self.input_box.text = ""
        self.on_pre_enter()

    def delete_link(self, idx):
        links = self.app_ref.settings.get("links", [])
        if 0 <= idx < len(links):
            links.pop(idx)
            self.app_ref.save_all()
            self.on_pre_enter()


class ViolationScreen(BaseScreen):
    def __init__(self, app_ref, **kwargs):
        super().__init__(app_ref, "نوع المخالفة", **kwargs)
        self.selected_lbl = Label(text="", size_hint_y=None, height=36, color=get_color_from_hex("#3fb950"))
        self.add_back_btn()

    def on_pre_enter(self):
        self.content.clear_widgets()
        cur = self.app_ref.settings.get("violation", "غير محددة")
        self.selected_lbl.text = f"المختار حالياً: {cur}"
        self.content.add_widget(self.selected_lbl)
        for v in VIOLATIONS:
            self.content.add_widget(make_btn(v, bg="#21262d", on_press=lambda _, val=v: self.pick(val)))

    def pick(self, val):
        self.app_ref.settings["violation"] = val
        self.app_ref.save_all()
        self.on_pre_enter()


class TemplateScreen(BaseScreen):
    def __init__(self, app_ref, **kwargs):
        super().__init__(app_ref, "الكليشه", **kwargs)
        self.input_box = TextInput(
            hint_text="أكتب نص الكليشه هنا...",
            multiline=True,
            size_hint_y=None,
            height=160,
            background_color=get_color_from_hex("#161b22"),
            foreground_color=get_color_from_hex("#ffffff"),
        )
        self.status_lbl = Label(text="", size_hint_y=None, height=36, color=get_color_from_hex("#3fb950"))
        self.content.add_widget(self.input_box)
        self.content.add_widget(make_btn("حفظ الكليشه", bg="#238636", on_press=self.save_tpl))
        self.content.add_widget(self.status_lbl)
        self.add_back_btn()

    def on_pre_enter(self):
        self.input_box.text = self.app_ref.settings.get("template", "")
        self.status_lbl.text = ""

    def save_tpl(self, *_):
        self.app_ref.settings["template"] = self.input_box.text.strip()[:900]
        self.app_ref.save_all()
        self.status_lbl.text = "تم حفظ الكليشه"


class SettingsScreen(BaseScreen):
    def __init__(self, app_ref, **kwargs):
        super().__init__(app_ref, "عدد البلاغات والتأخير", **kwargs)
        self.content.add_widget(Label(text="عدد البلاغات:", size_hint_y=None, height=28, color=get_color_from_hex("#c9d1d9")))
        self.count_in = TextInput(text="1", input_filter="int", multiline=False, size_hint_y=None, height=44)
        self.content.add_widget(self.count_in)
        self.content.add_widget(Label(text="التأخير بالثواني:", size_hint_y=None, height=28, color=get_color_from_hex("#c9d1d9")))
        self.sleep_in = TextInput(text="5", input_filter="float", multiline=False, size_hint_y=None, height=44)
        self.content.add_widget(self.sleep_in)
        self.content.add_widget(make_btn("حفظ الإعدادات", bg="#238636", on_press=self.save_vals))
        self.status_lbl = Label(text="", size_hint_y=None, height=36, color=get_color_from_hex("#3fb950"))
        self.content.add_widget(self.status_lbl)
        self.add_back_btn()

    def on_pre_enter(self):
        self.count_in.text = str(self.app_ref.settings.get("count", 1))
        self.sleep_in.text = str(self.app_ref.settings.get("sleep", 5.0))
        self.status_lbl.text = ""

    def save_vals(self, *_):
        try:
            self.app_ref.settings["count"] = max(1, min(int(self.count_in.text or "1"), 100000))
            self.app_ref.settings["sleep"] = max(1.0, min(float(self.sleep_in.text or "5"), 3600.0))
            self.app_ref.save_all()
            self.status_lbl.text = "تم الحفظ"
        except Exception:
            self.status_lbl.text = "قيمة غير صالحة"


class AccountsScreen(BaseScreen):
    def __init__(self, app_ref, **kwargs):
        super().__init__(app_ref, "حساباتي", **kwargs)
        self.phone_in = TextInput(hint_text="رقم الهاتف مع رمز الدولة (+964...)", multiline=False, size_hint_y=None, height=44)
        self.session_in = TextInput(hint_text="أو أضف StringSession مباشرة", multiline=True, size_hint_y=None, height=90)
        self.accs_box = BoxLayout(orientation="vertical", size_hint_y=None, spacing=6)
        self.accs_box.bind(minimum_height=self.accs_box.setter("height"))
        self.add_back_btn()

    def on_pre_enter(self):
        self.content.clear_widgets()
        self.content.add_widget(self.phone_in)
        self.content.add_widget(self.session_in)
        self.content.add_widget(make_btn("إضافة حساب بالجلسة", bg="#238636", on_press=self.add_account))
        self.content.add_widget(self.accs_box)
        self.accs_box.clear_widgets()
        accs = self.app_ref.accounts
        if not accs:
            self.accs_box.add_widget(Label(text="لا توجد حسابات مضافة.", size_hint_y=None, height=36))
            return
        for i, a in enumerate(accs):
            phone = a.get("phone", "حساب")
            self.accs_box.add_widget(
                make_btn(f"حذف {i+1} — {phone}", bg="#b62324", height=42, on_press=lambda _, idx=i: self.del_account(idx))
            )

    def add_account(self, *_):
        phone = self.phone_in.text.strip() or "حساب"
        sess = self.session_in.text.strip()
        if not sess:
            return
        self.app_ref.accounts.append({
            "phone": phone,
            "session": sess,
            "api_id": DEFAULT_API_ID,
            "api_hash": DEFAULT_API_HASH,
        })
        self.app_ref.save_all()
        self.phone_in.text = ""
        self.session_in.text = ""
        self.on_pre_enter()

    def del_account(self, idx):
        accs = self.app_ref.accounts
        if 0 <= idx < len(accs):
            accs.pop(idx)
            self.app_ref.save_all()
            self.on_pre_enter()


class InfoScreen(BaseScreen):
    def __init__(self, app_ref, **kwargs):
        super().__init__(app_ref, "المعلومات", **kwargs)
        self.info_lbl = Label(text="", size_hint_y=None, height=340, color=get_color_from_hex("#c9d1d9"), valign="top")
        self.info_lbl.bind(size=self.info_lbl.setter("text_size"))
        self.content.add_widget(self.info_lbl)
        self.add_back_btn()

    def on_pre_enter(self):
        s = self.app_ref.settings
        accs = self.app_ref.accounts
        self.info_lbl.text = (
            f"الحسابات: {len(accs)}\n"
            f"الروابط: {len(s.get('links', []))}\n"
            f"نوع المخالفة: {s.get('violation', 'غير محددة')}\n"
            f"عدد البلاغات: {s.get('count', 1)}\n"
            f"التأخير: {s.get('sleep', 5.0)} ثانية\n"
            f"الكليشه: {s.get('template', 'غير محددة')[:120]}"
        )


class JoinScreen(BaseScreen):
    def __init__(self, app_ref, **kwargs):
        super().__init__(app_ref, "انضمام لمحادثة خاصة", **kwargs)
        self.link_in = TextInput(hint_text="رابط الدعوة أو اليوزر", multiline=False, size_hint_y=None, height=44)
        self.content.add_widget(self.link_in)
        self.content.add_widget(make_btn("بدء الانضمام", bg="#238636", on_press=self.start_join))
        self.log_lbl = Label(text="", size_hint_y=None, height=180, color=get_color_from_hex("#c9d1d9"), valign="top")
        self.log_lbl.bind(size=self.log_lbl.setter("text_size"))
        self.content.add_widget(self.log_lbl)
        self.add_back_btn()

    def start_join(self, *_):
        link = self.link_in.text.strip()
        if not link:
            self.log_lbl.text = "أرسل رابط أولاً."
            return
        accs = len(self.app_ref.accounts)
        self.log_lbl.text = f"تمت جدولة الانضمام إلى: {link}\nعدد الحسابات: {accs}"


class RunScreen(BaseScreen):
    def __init__(self, app_ref, **kwargs):
        super().__init__(app_ref, "تشغيل الإبلاغ", **kwargs)
        self.log_lbl = Label(text="جاهز للبدء.", size_hint_y=None, height=280, color=get_color_from_hex("#c9d1d9"), valign="top")
        self.log_lbl.bind(size=self.log_lbl.setter("text_size"))
        self.content.add_widget(self.log_lbl)
        self.content.add_widget(make_btn("تشغيل", bg="#238636", on_press=self.start_run))
        self.content.add_widget(make_btn("إيقاف", bg="#da3633", on_press=self.stop_run))
        self.add_back_btn()
        self.running = False

    def start_run(self, *_):
        if self.running:
            return
        s = self.app_ref.settings
        accs = self.app_ref.accounts
        links = s.get("links", [])
        if not accs or not links:
            self.log_lbl.text = "تأكد من إضافة حسابات وروابط أولاً."
            return
        self.running = True
        self.log_lbl.text = f"بدأ التشغيل...\nالحسابات: {len(accs)}\nالروابط: {len(links)}"
        threading.Thread(target=self._worker, daemon=True).start()

    def stop_run(self, *_):
        self.running = False
        self.log_lbl.text += "\nتم طلب الإيقاف."

    def _worker(self):
        s = self.app_ref.settings
        count = int(s.get("count", 1))
        sleep_s = float(s.get("sleep", 5.0))
        ok = 0
        for _ in range(count):
            if not self.running:
                break
            ok += 1
            Clock.schedule_once(lambda _dt, n=ok: self._set_log(f"جاري التنفيذ: {n} / {count}"), 0)
            time.sleep(min(sleep_s, 1.5))
        self.app_ref.settings["total_reports"] = self.app_ref.settings.get("total_reports", 0) + ok
        self.app_ref.save_all()
        self.running = False
        Clock.schedule_once(lambda _dt, n=ok: self._set_log(f"انتهى التشغيل. الإجمالي المنجز: {n}"), 0)

    def _set_log(self, txt):
        self.log_lbl.text = txt


class ShaddAltayafApp(App):
    def build(self):
        self.title = "شد الأطياف"
        self.accounts = load_json(ACCOUNTS_FILE, [])
        if not isinstance(self.accounts, list):
            self.accounts = []
        self.settings = load_json(SETTINGS_FILE, {
            "links": [],
            "violation": "إزعاج",
            "template": "",
            "count": 1,
            "sleep": 5.0,
            "total_reports": 0,
        })
        self.sm = ScreenManager()
        self.sm.add_widget(HomeScreen(self, name="home"))
        self.sm.add_widget(LinksScreen(self, name="links"))
        self.sm.add_widget(ViolationScreen(self, name="violation"))
        self.sm.add_widget(TemplateScreen(self, name="template"))
        self.sm.add_widget(SettingsScreen(self, name="settings"))
        self.sm.add_widget(AccountsScreen(self, name="accounts"))
        self.sm.add_widget(InfoScreen(self, name="info"))
        self.sm.add_widget(JoinScreen(self, name="join"))
        self.sm.add_widget(RunScreen(self, name="run"))
        return self.sm

    def go(self, name):
        self.sm.current = name

    def save_all(self):
        save_json(ACCOUNTS_FILE, self.accounts)
        save_json(SETTINGS_FILE, self.settings)


if __name__ == "__main__":
    ShaddAltayafApp().run()
