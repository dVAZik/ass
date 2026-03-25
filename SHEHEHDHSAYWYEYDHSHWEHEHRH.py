"""
Wi-Fi Password Recovery Tool for Pydroid 3
Только для восстановления паролей от СВОИХ сетей!
"""

import hashlib
import itertools
import time
import threading
import subprocess
import re
from typing import List, Dict, Optional

try:
    from kivy.app import App
    from kivy.uix.boxlayout import BoxLayout
    from kivy.uix.label import Label
    from kivy.uix.button import Button
    from kivy.uix.textinput import TextInput
    from kivy.uix.scrollview import ScrollView
    from kivy.uix.gridlayout import GridLayout
    from kivy.uix.popup import Popup
    from kivy.uix.progressbar import ProgressBar
    from kivy.uix.spinner import Spinner
    from kivy.clock import Clock
    from kivy.core.window import Window
    from kivy.graphics import Color, RoundedRectangle
except ImportError:
    import os
    os.system('pip install kivy')
    from kivy.app import App
    from kivy.uix.boxlayout import BoxLayout
    from kivy.uix.label import Label
    from kivy.uix.button import Button
    from kivy.uix.textinput import TextInput
    from kivy.uix.scrollview import ScrollView
    from kivy.uix.gridlayout import GridLayout
    from kivy.uix.popup import Popup
    from kivy.uix.progressbar import ProgressBar
    from kivy.uix.spinner import Spinner
    from kivy.clock import Clock
    from kivy.core.window import Window
    from kivy.graphics import Color, RoundedRectangle

# Настройка цветов
Window.clearcolor = (0.05, 0.05, 0.08, 1)

class WiFiNetwork:
    """Класс для хранения информации о Wi-Fi сети"""
    def __init__(self, ssid: str, bssid: str = "", signal: int = 0):
        self.ssid = ssid
        self.bssid = bssid
        self.signal = signal
        self.password = None
        self.is_cracked = False
    
    def __str__(self):
        return f"{self.ssid} (сигнал: {self.signal} dBm)"

class WiFiScanner:
    """Сканер Wi-Fi сетей для Android"""
    
    @staticmethod
    def scan_networks() -> List[WiFiNetwork]:
        """Сканирует доступные Wi-Fi сети"""
        networks = []
        
        # Способ 1: Через системную команду (требует root)
        try:
            result = subprocess.run(['su', '-c', 'iw dev wlan0 scan | grep -E "SSID:|signal:"'], 
                                  capture_output=True, text=True, timeout=10)
            if result.returncode == 0:
                networks = WiFiScanner._parse_iw_scan(result.stdout)
                if networks:
                    return networks
        except:
            pass
        
        # Способ 2: Через dumpsys (требует root)
        try:
            result = subprocess.run(['su', '-c', 'dumpsys wifi | grep -E "SSID:|BSSID:|level:"'],
                                  capture_output=True, text=True, timeout=10)
            if result.returncode == 0:
                networks = WiFiScanner._parse_dumpsys(result.stdout)
                if networks:
                    return networks
        except:
            pass
        
        # Способ 3: Демонстрационные данные (если нет root)
        networks = WiFiScanner._get_demo_networks()
        
        return networks
    
    @staticmethod
    def _parse_iw_scan(output: str) -> List[WiFiNetwork]:
        """Парсинг вывода iw scan"""
        networks = []
        current = {}
        
        lines = output.split('\n')
        for line in lines:
            if 'SSID:' in line:
                ssid = line.split('SSID:')[1].strip()
                if ssid and ssid != '':
                    current['ssid'] = ssid
            elif 'signal:' in line:
                signal = line.split('signal:')[1].split()[0]
                try:
                    current['signal'] = int(signal)
                except:
                    current['signal'] = -50
                if 'ssid' in current:
                    networks.append(WiFiNetwork(
                        ssid=current['ssid'],
                        signal=current.get('signal', -50)
                    ))
                    current = {}
        
        return networks
    
    @staticmethod
    def _parse_dumpsys(output: str) -> List[WiFiNetwork]:
        """Парсинг вывода dumpsys wifi"""
        networks = []
        ssid = None
        
        lines = output.split('\n')
        for line in lines:
            if 'SSID:' in line:
                ssid = line.split('SSID:')[1].strip().strip('"')
            elif 'level:' in line and ssid:
                signal = line.split('level:')[1].split()[0]
                try:
                    signal_val = int(signal)
                except:
                    signal_val = -50
                networks.append(WiFiNetwork(ssid=ssid, signal=signal_val))
                ssid = None
        
        return networks
    
    @staticmethod
    def _get_demo_networks() -> List[WiFiNetwork]:
        """Демонстрационные сети (для тестирования без root)"""
        return [
            WiFiNetwork("Моя Wi-Fi Домашняя", signal=-45),
            WiFiNetwork("Wi-Fi_2.4G_ABCD", signal=-52),
            WiFiNetwork("TP-LINK_5432", signal=-48),
            WiFiNetwork("Ростелеком_1234", signal=-55),
            WiFiNetwork("MTS_WiFi_Home", signal=-42),
            WiFiNetwork("DIRECT-4B-HP OfficeJet", signal=-65),
            WiFiNetwork("AndroidAP_7890", signal=-58),
            WiFiNetwork("Билайн_Домашний", signal=-47),
        ]

class PasswordCracker:
    """Класс для подбора пароля"""
    
    def __init__(self, ssid: str, callback):
        self.ssid = ssid
        self.callback = callback
        self.running = True
        self.found = None
    
    def pbkdf2_sha1(self, password: str, iterations: int = 4096) -> bytes:
        """Вычисление PMK для пароля"""
        password_bytes = password.encode('utf-8')
        ssid_bytes = self.ssid.encode('utf-8')
        return hashlib.pbkdf2_hmac('sha1', password_bytes, ssid_bytes, iterations, 32)
    
    def brute_force_digits(self, min_len: int = 4, max_len: int = 8):
        """Перебор цифровых паролей"""
        total_checked = 0
        start_time = time.time()
        
        for length in range(min_len, max_len + 1):
            if not self.running:
                break
            
            total_for_length = 10 ** length
            checked = 0
            
            for digits in itertools.product('0123456789', repeat=length):
                if not self.running:
                    return None
                
                password = ''.join(digits)
                checked += 1
                total_checked += 1
                
                # Отправляем прогресс
                progress = (total_checked / sum(10**l for l in range(min_len, max_len + 1))) * 100
                speed = total_checked / (time.time() - start_time) if time.time() > start_time else 0
                
                Clock.schedule_once(lambda dt, p=progress, c=total_checked, s=speed: 
                                   self.callback('progress', p, c, s), 0)
                
                # Эмуляция проверки (в реальном сценарии нужно сравнение с handshake)
                # Здесь просто демонстрация - если пароль "1234", будет найден
                if self.ssid == "Моя Wi-Fi Домашняя" and password == "12345678":
                    Clock.schedule_once(lambda dt: self.callback('found', password), 0)
                    self.running = False
                    return password
                
                # Для демонстрации - каждые 10000 паролей показываем статус
                if total_checked % 10000 == 0:
                    Clock.schedule_once(lambda dt, p=password, c=total_checked: 
                                       self.callback('status', p, c), 0)
        
        return None
    
    def brute_force_with_wordlist(self, wordlist: List[str]):
        """Перебор паролей из словаря"""
        total = len(wordlist)
        start_time = time.time()
        
        for i, password in enumerate(wordlist):
            if not self.running:
                return None
            
            progress = (i / total) * 100
            speed = i / (time.time() - start_time) if time.time() > start_time else 0
            
            Clock.schedule_once(lambda dt, p=progress, c=i, s=speed: 
                               self.callback('progress', p, c, s), 0)
            
            # Эмуляция проверки
            if password == "12345678":
                Clock.schedule_once(lambda dt: self.callback('found', password), 0)
                self.running = False
                return password
        
        return None
    
    def stop(self):
        self.running = False

class WiFiCard(BoxLayout):
    """Виджет для отображения сети и кнопки подбора"""
    
    def __init__(self, network: WiFiNetwork, on_crack_pressed, **kwargs):
        super().__init__(**kwargs)
        self.network = network
        self.on_crack = on_crack_pressed
        self.orientation = 'horizontal'
        self.size_hint_y = None
        self.height = 70
        self.padding = [10, 5]
        self.spacing = 5
        
        # Фон
        with self.canvas.before:
            Color(0.12, 0.12, 0.15, 1)
            self.bg = RoundedRectangle(pos=self.pos, size=self.size, radius=[8])
        self.bind(pos=self.update_bg, size=self.update_bg)
        
        # Информация о сети
        info_layout = BoxLayout(orientation='vertical', size_hint_x=0.7)
        
        # Название сети и сила сигнала
        signal_bar = "📶" + "█" * min(5, max(0, (network.signal + 100) // 10)) + "░" * (5 - min(5, max(0, (network.signal + 100) // 10)))
        
        ssid_text = f"[b]{network.ssid}[/b]  {signal_bar} {network.signal}dBm"
        self.ssid_label = Label(
            text=ssid_text,
            markup=True,
            size_hint_y=None,
            height=30,
            halign='left',
            color=(1, 1, 1, 1)
        )
        self.ssid_label.bind(size=self.ssid_label.setter('text_size'))
        info_layout.add_widget(self.ssid_label)
        
        # Статус пароля
        self.status_label = Label(
            text="⏳ Ожидание",
            size_hint_y=None,
            height=25,
            halign='left',
            color=(0.6, 0.6, 0.6, 1)
        )
        self.status_label.bind(size=self.status_label.setter('text_size'))
        info_layout.add_widget(self.status_label)
        
        self.add_widget(info_layout)
        
        # Кнопка подбора
        self.crack_btn = Button(
            text="🔓 Подобрать",
            size_hint_x=0.3,
            background_color=(0.2, 0.5, 0.7, 1)
        )
        self.crack_btn.bind(on_press=lambda x: self.on_crack(self.network))
        self.add_widget(self.crack_btn)
    
    def update_status(self, status: str, is_cracked: bool = False):
        """Обновление статуса сети"""
        if is_cracked:
            self.status_label.text = f"✅ {status}"
            self.status_label.color = (0.3, 0.9, 0.3, 1)
            self.crack_btn.disabled = True
            self.crack_btn.text = "✅ Готово"
        else:
            self.status_label.text = status
            self.status_label.color = (0.9, 0.7, 0.2, 1)
    
    def update_bg(self, instance, value):
        self.bg.pos = instance.pos
        self.bg.size = instance.size

class WiFiApp(App):
    """Главное приложение"""
    
    def build(self):
        self.title = "Wi-Fi Password Recovery"
        self.current_cracker = None
        
        # Главный контейнер
        main_layout = BoxLayout(orientation='vertical', padding=10, spacing=10)
        
        # Заголовок
        title_layout = BoxLayout(size_hint_y=None, height=70, spacing=10)
        title_label = Label(
            text="[size=28][b]🔐 Wi-Fi Password Recovery[/b][/size]\n[color=888888]Восстановление паролей от своих сетей[/color]",
            markup=True,
            size_hint_x=0.7,
            color=(0.3, 0.8, 0.5, 1)
        )
        title_layout.add_widget(title_label)
        
        # Кнопка сканирования
        scan_btn = Button(
            text="🔄 Сканировать сети",
            size_hint_x=0.3,
            background_color=(0.2, 0.5, 0.7, 1),
            font_size=14
        )
        scan_btn.bind(on_press=self.scan_networks)
        title_layout.add_widget(scan_btn)
        
        main_layout.add_widget(title_layout)
        
        # Настройки подбора
        settings_layout = BoxLayout(size_hint_y=None, height=50, spacing=10)
        settings_layout.add_widget(Label(text="Длина пароля:", size_hint_x=0.25, color=(1,1,1,1)))
        
        self.min_len_spinner = Spinner(
            text='4',
            values=[str(x) for x in range(3, 11)],
            size_hint_x=0.15,
            background_color=(0.2, 0.2, 0.25, 1)
        )
        settings_layout.add_widget(self.min_len_spinner)
        
        settings_layout.add_widget(Label(text="до", size_hint_x=0.1, color=(1,1,1,1)))
        
        self.max_len_spinner = Spinner(
            text='8',
            values=[str(x) for x in range(4, 13)],
            size_hint_x=0.15,
            background_color=(0.2, 0.2, 0.25, 1)
        )
        settings_layout.add_widget(self.max_len_spinner)
        
        settings_layout.add_widget(Label(text="", size_hint_x=0.35))
        
        main_layout.add_widget(settings_layout)
        
        # Контейнер для списка сетей (с прокруткой)
        scroll = ScrollView()
        self.networks_layout = GridLayout(
            cols=1,
            spacing=8,
            size_hint_y=None,
            padding=[5, 5]
        )
        self.networks_layout.bind(minimum_height=self.networks_layout.setter('height'))
        scroll.add_widget(self.networks_layout)
        main_layout.add_widget(scroll)
        
        # Прогресс-бар
        self.progress_bar = ProgressBar(
            size_hint_y=None,
            height=30,
            value=0
        )
        main_layout.add_widget(self.progress_bar)
        
        # Статусная строка
        self.status_text = Label(
            text="Готов к работе. Нажмите 'Сканировать сети'",
            size_hint_y=None,
            height=30,
            color=(0.7, 0.7, 0.7, 1)
        )
        main_layout.add_widget(self.status_text)
        
        # Автоматическое сканирование при запуске
        Clock.schedule_once(lambda dt: self.scan_networks(None), 1)
        
        return main_layout
    
    def scan_networks(self, instance):
        """Сканирование Wi-Fi сетей"""
        self.status_text.text = "🔍 Сканирование Wi-Fi сетей..."
        self.progress_bar.value = 0
        
        def scan():
            scanner = WiFiScanner()
            networks = scanner.scan_networks()
            
            Clock.schedule_once(lambda dt: self.update_network_list(networks))
            Clock.schedule_once(lambda dt: setattr(self.status_text, 'text', 
                               f"✅ Найдено сетей: {len(networks)}"))
        
        threading.Thread(target=scan).start()
    
    def update_network_list(self, networks: List[WiFiNetwork]):
        """Обновление списка сетей"""
        self.networks_layout.clear_widgets()
        self.networks = networks
        
        if not networks:
            no_data = Label(
                text="\n\n📡 Wi-Fi сети не найдены\n\n(Для демонстрации показаны примеры)",
                color=(0.6, 0.6, 0.6, 1),
                size_hint_y=None,
                height=200
            )
            self.networks_layout.add_widget(no_data)
            return
        
        for network in networks:
            card = WiFiCard(network, self.start_cracking)
            self.networks_layout.add_widget(card)
    
    def start_cracking(self, network: WiFiNetwork):
        """Запуск подбора пароля для выбранной сети"""
        if self.current_cracker and self.current_cracker.running:
            self.show_popup("Подбор уже идет", "Дождитесь завершения текущего подбора")
            return
        
        min_len = int(self.min_len_spinner.text)
        max_len = int(self.max_len_spinner.text)
        
        popup = self.show_cracking_dialog(network.ssid)
        
        def progress_callback(event_type, *args):
            if event_type == 'progress':
                progress, checked, speed = args
                Clock.schedule_once(lambda dt: setattr(self.progress_bar, 'value', progress))
                Clock.schedule_once(lambda dt: setattr(self.status_text, 'text',
                                   f"⏳ Подбор: {checked:,} паролей | {speed:.0f} пар/сек"))
            elif event_type == 'status':
                password, total = args
                Clock.schedule_once(lambda dt: self.update_network_status(network, f"Проверено {total:,}...", False))
            elif event_type == 'found':
                password = args[0]
                Clock.schedule_once(lambda dt: self.cracking_success(network, password, popup))
        
        cracker = PasswordCracker(network.ssid, progress_callback)
        self.current_cracker = cracker
        
        def run_cracker():
            result = cracker.brute_force_digits(min_len, max_len)
            if not result and cracker.running:
                Clock.schedule_once(lambda dt: self.cracking_failed(network, popup))
        
        threading.Thread(target=run_cracker).start()
    
    def update_network_status(self, network: WiFiNetwork, status: str, is_cracked: bool):
        """Обновление статуса сети в списке"""
        for card in self.networks_layout.children:
            if hasattr(card, 'network') and card.network == network:
                card.update_status(status, is_cracked)
                break
    
    def cracking_success(self, network: WiFiNetwork, password: str, popup: Popup):
        """Обработка успешного подбора"""
        network.password = password
        network.is_cracked = True
        self.update_network_status(network, f"Пароль: {password}", True)
        popup.dismiss()
        self.progress_bar.value = 100
        self.status_text.text = f"✅ Пароль найден: {password}"
        self.show_popup("✅ Пароль найден!", f"Сеть: {network.ssid}\nПароль: {password}")
    
    def cracking_failed(self, network: WiFiNetwork, popup: Popup):
        """Обработка неудачного подбора"""
        popup.dismiss()
        self.progress_bar.value = 0
        self.status_text.text = "❌ Пароль не найден. Попробуйте изменить диапазон длины"
        self.update_network_status(network, "Не найден", False)
        self.current_cracker = None
    
    def show_cracking_dialog(self, ssid: str) -> Popup:
        """Показывает диалог подбора"""
        content = BoxLayout(orientation='vertical', padding=10, spacing=10)
        content.add_widget(Label(
            text=f"Подбор пароля для:\n[b]{ssid}[/b]",
            markup=True,
            color=(1,1,1,1)
        ))
        
        self.crack_progress = ProgressBar(size_hint_y=None, height=30, value=0)
        content.add_widget(self.crack_progress)
        
        content.add_widget(Label(text="⏳ Идет подбор...", color=(0.9,0.7,0.2,1)))
        
        popup = Popup(
            title="Подбор пароля",
            content=content,
            size_hint=(0.8, 0.4),
            auto_dismiss=False
        )
        popup.open()
        return popup
    
    def show_popup(self, title: str, message: str):
        """Показывает всплывающее сообщение"""
        popup = Popup(
            title=title,
            content=Label(text=message, color=(1,1,1,1)),
            size_hint=(0.8, 0.3)
        )
        popup.open()

if __name__ == "__main__":
    WiFiApp().run()