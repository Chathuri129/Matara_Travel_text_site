import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import json
import hashlib
import os
import csv
import logging
from datetime import datetime
from collections import Counter, defaultdict
import re
import sys
import numpy as np

# 1. SYSTEM CONFIGURATION & IMPORTS
# Setup Logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger("DreamAnalytics")

# Check for Matplotlib
try:
    import matplotlib.pyplot as plt
    import matplotlib
    matplotlib.use('TkAgg')
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
    from matplotlib.figure import Figure
    import matplotlib.patches as mpatches

    # Configure Matplotlib for Dark Theme
    plt.style.use('dark_background')
    matplotlib.rcParams['font.family'] = 'Segoe UI'
    matplotlib.rcParams['axes.edgecolor'] = '#333333'
    matplotlib.rcParams['axes.labelcolor'] = 'white'
    matplotlib.rcParams['xtick.color'] = '#cccccc'
    matplotlib.rcParams['ytick.color'] = '#cccccc'
    matplotlib.rcParams['toolbar'] = 'None'  # Hide default toolbar buttons

    MATPLOTLIB_AVAILABLE = True
except ImportError:
    logger.error("Matplotlib not found. Visualizations disabled.")
    MATPLOTLIB_AVAILABLE = False

# 2. THEME MANAGER
class Theme:
    """Centralized Theme Management for Professional Dark Mode"""
    COLORS = {
        "app_bg": "#181818",        # Main Background
        "panel_bg": "#202020",      # Secondary Background
        "card_bg": "#2d2d2d",       # Card/Widget Background
        "primary": "#0078d7",       # Corporate Blue
        "primary_hover": "#1084e3",
        "secondary": "#444444",     # Gray Buttons
        "accent": "#00b894",        # Success/Teal
        "warning": "#fdcb6e",       # Orange
        "danger": "#d63031",        # Red
        "text_main": "#ffffff",
        "text_dim": "#a0a0a0",
        "border": "#3e3e42",
        "chart_colors": ["#0078d7", "#00b894", "#fdcb6e", "#0c881f", "#bd5d8a", "#62094A"]
    }

    FONTS = {
        "h1": ("Segoe UI", 22, "bold"),
        "h2": ("Segoe UI", 16, "bold"),
        "h3": ("Segoe UI", 12, "bold"),
        "body": ("Segoe UI", 10),
        "body_bold": ("Segoe UI", 10, "bold"),
        "kpi_val": ("Segoe UI", 26, "bold"),
        "kpi_lbl": ("Segoe UI", 9, "bold"),
        "mono": ("Consolas", 10)
    }

    @staticmethod
    def configure_ttk_styles():
        """Apply the theme to standard TTK widgets"""
        style = ttk.Style()
        style.theme_use('clam')

        c = Theme.COLORS

        # Treeview (Data Grid)
        style.configure("Treeview",
                        background=c["card_bg"],
                        fieldbackground=c["card_bg"],
                        foreground=c["text_main"],
                        rowheight=30,
                        borderwidth=0)

        style.configure("Treeview.Heading",
                        background=c["panel_bg"],
                        foreground=c["text_main"],
                        font=Theme.FONTS["body_bold"],
                        relief="flat")

        style.map("Treeview",
                  background=[('selected', c["primary"])],
                  foreground=[('selected', 'white')])

        # Notebook (Tabs)
        style.configure("TNotebook", background=c["app_bg"], borderwidth=0)
        style.configure("TNotebook.Tab",
                        background=c["panel_bg"],
                        foreground=c["text_dim"],
                        padding=[20, 10],
                        font=Theme.FONTS["body"])

        style.map("TNotebook.Tab",
                  background=[('selected', c["primary"])],
                  foreground=[('selected', 'white')])

        # Scrollbars
        style.configure("Vertical.TScrollbar",
                        gripcount=0,
                        background=c["secondary"],
                        darkcolor=c["app_bg"],
                        lightcolor=c["app_bg"],
                        troughcolor=c["app_bg"],
                        bordercolor=c["app_bg"],
                        arrowcolor="white")

# 3. BACKEND SERVICES
class AuthenticationService:
    """Handles User Login and Security"""
    def __init__(self, users_file="users.json"):
        self.users_file = users_file
        self.users = {}
        self.load_users()

    def load_users(self):
        if not os.path.exists(self.users_file):
            logger.info("No users file found. Creating default admin.")
            # Default: admin / admin123
            self.register_user("admin", "admin123", "Administrator")
        else:
            try:
                with open(self.users_file, 'r') as f:
                    self.users = json.load(f)
            except Exception as e:
                logger.error(f"Failed to load users: {e}")
                self.users = {}

    def save_users(self):
        try:
            with open(self.users_file, 'w') as f:
                json.dump(self.users, f, indent=4)
        except Exception as e:
            logger.error(f"Failed to save users: {e}")

    def register_user(self, username, password, role="User"):
        hashed = hashlib.sha256(password.encode()).hexdigest()
        self.users[username] = {
            "password": hashed,
            "role": role,
            "created_at": datetime.now().isoformat()
        }
        self.save_users()

    def authenticate(self, username, password):
        if username in self.users:
            hashed_input = hashlib.sha256(password.encode()).hexdigest()
            if self.users[username]["password"] == hashed_input:
                logger.info(f"User {username} logged in successfully.")
                return True
        logger.warning(f"Failed login attempt for {username}")
        return False

    def get_role(self, username):
        return self.users.get(username, {}).get("role", "User")

class DataService:
    """Handles CSV parsing, data cleaning, and statistical analysis"""

    REQUIRED_COLUMNS = ['book', 'author', 'publication date', 'language', 'book publisher', 'ISBN', 'BNB id']

    def __init__(self):
        self.raw_data = []
        self.cleaned_data = []

    def load_csv(self, file_path):
        """Loads CSV with robust encoding and error handling"""
        if not os.path.exists(file_path):
            raise FileNotFoundError("Selected file does not exist.")

        loaded_count = 0
        self.raw_data = []
        self.cleaned_data = []

        try:
            # utf-8-sig handles BOM characters automatically
            with open(file_path, 'r', encoding='utf-8-sig') as f:
                reader = csv.DictReader(f)

                # Check for headers
                headers = reader.fieldnames
                if not headers:
                    raise ValueError("CSV file is empty or missing headers.")

                # Loose check for columns (case-insensitive mapping could be added here)

                for row in reader:
                    # Robust Mapping
                    clean_row = {
                        'title': row.get('book', 'Unknown Title').strip(),
                        'author': row.get('author', 'Unknown Author').strip(),
                        'publisher': row.get('book publisher', 'Unknown Publisher').strip(),
                        'isbn': row.get('ISBN', '').strip(),
                        'language': row.get('language', 'Unknown').strip(),
                        'bnb_id': row.get('BNB id', '').strip(),
                        'date_raw': row.get('publication date', '').strip()
                    }

                    # Year Parsing Logic
                    clean_row['year'] = self._extract_year(clean_row['date_raw'])

                    self.cleaned_data.append(clean_row)
                    loaded_count += 1

            logger.info(f"Loaded {loaded_count} records from {file_path}")
            return self.cleaned_data

        except Exception as e:
            logger.error(f"CSV Load Error: {e}")
            raise e

    def _extract_year(self, date_str):
        """Helper to extract 4-digit year from various date formats"""
        if not date_str: return 0
        try:
            # Look for 4 consecutive digits
            match = re.search(r'\d{4}', str(date_str))
            if match:
                return int(match.group(0))
        except:
            pass
        return 0

    # --- ANALYTICS METHODS ---

    def get_kpi_summary(self):
        """Returns list of tuples for KPI cards"""
        if not self.cleaned_data:
            return []

        total = len(self.cleaned_data)
        authors = len(set(d['author'] for d in self.cleaned_data))
        publishers = len(set(d['publisher'] for d in self.cleaned_data))
        missing_isbn = sum(1 for d in self.cleaned_data if not d['isbn'])

        return [
            ("Total Books", f"{total:,}", "primary"),
            ("Unique Authors", f"{authors:,}", "accent"),
            ("Active Publishers", f"{publishers:,}", "warning"),
            ("Missing ISBNs", f"{missing_isbn:,}", "danger")
        ]

    def get_trend_data(self):
        """Data for Line Chart"""
        valid_years = [d['year'] for d in self.cleaned_data if d['year'] > 1800 and d['year'] <= datetime.now().year]
        return dict(sorted(Counter(valid_years).items()))

    def get_top_authors(self, limit=5):
        """Data for Bar Chart"""
        # Filter out 'Unknown Author' if desired, keeping for now
        authors = [d['author'] for d in self.cleaned_data if d['author']]
        return dict(Counter(authors).most_common(limit))

    def get_language_dist(self, limit=6):
        """Data for Donut Chart"""
        langs = [d['language'] for d in self.cleaned_data if d['language']]
        counts = Counter(langs).most_common(limit)
        return dict(counts)

    def get_publisher_stats(self, limit=10):
        """Data for Bar Chart"""
        pubs = [d['publisher'] for d in self.cleaned_data if d['publisher']]
        return dict(Counter(pubs).most_common(limit))

    def get_isbn_status(self):
        """Data for Pie Chart"""
        total = len(self.cleaned_data)
        missing = sum(1 for d in self.cleaned_data if not d['isbn'])
        present = total - missing
        return {"With ISBN": present, "Missing ISBN": missing}

    def get_year_language_matrix(self):
        """Returns data for stacked bar chart by year and language"""
        # Filter valid data
        valid_data = [d for d in self.cleaned_data
                     if d['year'] > 1800 and d['year'] <= datetime.now().year
                     and d['language'] and d['language'] != 'Unknown']

        if not valid_data:
            return [], [], {}

        # Get all unique years and sort them
        years = sorted(set(d['year'] for d in valid_data))

        # Get top 5 languages by count
        lang_counts = Counter(d['language'] for d in valid_data)
        top_languages = [lang for lang, _ in lang_counts.most_common(5)]

        # Build matrix: matrix[year][language] = count
        matrix = defaultdict(lambda: defaultdict(int))
        for d in valid_data:
            year = d['year']
            lang = d['language'] if d['language'] in top_languages else "Other"
            matrix[year][lang] += 1

        # Add "Other" to languages list if there are languages outside top 5
        languages = top_languages.copy()
        if any(d['language'] not in top_languages for d in valid_data):
            languages.append("Other")

        return years, languages, matrix

# 4. CUSTOM UI COMPONENTS
class ToolTip:
    """Create a tooltip for a given widget"""
    def __init__(self, widget, text):
        self.widget = widget
        self.text = text
        self.tip_window = None
        self.widget.bind("<Enter>", self.show_tip)
        self.widget.bind("<Leave>", self.hide_tip)

    def show_tip(self, event=None):
        if self.tip_window or not self.text: return
        x, y, _, _ = self.widget.bbox("insert")
        x = x + self.widget.winfo_rootx() + 25
        y = y + self.widget.winfo_rooty() + 25
        self.tip_window = tw = tk.Toplevel(self.widget)
        tw.wm_overrideredirect(True)
        tw.wm_geometry(f"+{x}+{y}")
        label = tk.Label(tw, text=self.text, justify='left',
                         background="#ffffe0", relief='solid', borderwidth=1,
                         font=("tahoma", "8", "normal"))
        label.pack(ipadx=1)

    def hide_tip(self, event=None):
        if self.tip_window:
            self.tip_window.destroy()
            self.tip_window = None

class ModernButton(tk.Button):
    """Custom styled button with hover effects"""
    def __init__(self, parent, text, command, type="primary", tooltip=None):
        c = Theme.COLORS
        bg_color = c["primary"] if type == "primary" else c["danger"] if type == "danger" else c["secondary"]

        super().__init__(parent, text=text, command=command,
                         bg=bg_color, fg="white",
                         font=("Segoe UI", 10, "bold"), relief="flat",
                         activebackground=c["primary_hover"], activeforeground="white",
                         cursor="hand2", padx=15, pady=6)

        if tooltip:
            ToolTip(self, tooltip)

class TopNavButton(tk.Button):
    """Buttons for the top navigation bar"""
    def __init__(self, parent, text, command, selected=False):
        c = Theme.COLORS
        bg = c["card_bg"] if selected else c["panel_bg"]
        fg = "white" if selected else c["text_dim"]

        super().__init__(parent, text=text, command=command,
                         bg=bg, fg=fg,
                         font=("Segoe UI", 10, "bold"), relief="flat",
                         activebackground=c["card_bg"], activeforeground="white",
                         cursor="hand2", padx=15, pady=8)

class KPICard(tk.Frame):
    """Dashboard Statistic Card"""
    def __init__(self, parent, title, value, color_key):
        c = Theme.COLORS
        super().__init__(parent, bg=c["card_bg"], padx=20, pady=20)

        # Colored left border
        border = tk.Frame(self, bg=c.get(color_key, c["primary"]), width=5)
        border.pack(side="left", fill="y", padx=(0, 15))

        content = tk.Frame(self, bg=c["card_bg"])
        content.pack(side="left", fill="both", expand=True)

        self.lbl_value = tk.Label(content, text=value, font=Theme.FONTS["kpi_val"],
                                  bg=c["card_bg"], fg="white", anchor="w")
        self.lbl_value.pack(fill="x")

        tk.Label(content, text=title.upper(), font=Theme.FONTS["kpi_lbl"],
                 bg=c["card_bg"], fg=c["text_dim"], anchor="w").pack(fill="x")

    def update_val(self, val):
        self.lbl_value.config(text=val)

# 5. VIEWS (SCREENS)
class LoginView(tk.Frame):
    """Login Screen"""
    def __init__(self, master, auth_service, on_success):
        super().__init__(master, bg=Theme.COLORS["app_bg"])
        self.auth = auth_service
        self.on_success = on_success
        self.place(relwidth=1, relheight=1)

        self.setup_ui()

    def setup_ui(self):
        c = Theme.COLORS

        # Center Card
        card = tk.Frame(self, bg=c["panel_bg"], padx=40, pady=40)
        card.place(relx=0.5, rely=0.5, anchor="center", width=400)

        # Logo/Icon
        tk.Label(card, text="📚", font=("Segoe UI", 50), bg=c["panel_bg"], fg="white").pack(pady=(0, 10))
        tk.Label(card, text="DREAM BOOKS", font=Theme.FONTS["h1"], bg=c["panel_bg"], fg="white").pack()
        tk.Label(card, text="Professional Analytics", font=Theme.FONTS["body"], bg=c["panel_bg"], fg=c["text_dim"]).pack(pady=(0, 30))

        # Form
        tk.Label(card, text="USERNAME", font=Theme.FONTS["kpi_lbl"], bg=c["panel_bg"], fg=c["text_dim"]).pack(anchor="w")
        self.ent_user = ttk.Entry(card, font=Theme.FONTS["body"])
        self.ent_user.pack(fill="x", pady=(5, 15))

        tk.Label(card, text="PASSWORD", font=Theme.FONTS["kpi_lbl"], bg=c["panel_bg"], fg=c["text_dim"]).pack(anchor="w")
        self.ent_pass = ttk.Entry(card, font=Theme.FONTS["body"], show="●")
        self.ent_pass.pack(fill="x", pady=(5, 30))

        # Button
        self.login_button = ModernButton(card, "SECURE LOGIN", self.do_login)
        self.login_button.pack(fill="x")

        # Status
        self.lbl_status = tk.Label(card, text="", bg=c["panel_bg"], fg=c["danger"], font=Theme.FONTS["body"])
        self.lbl_status.pack(pady=10)

        # Bind Key
        self.master.bind('<Return>', lambda e: self.do_login())

    def do_login(self):
        u = self.ent_user.get()
        p = self.ent_pass.get()

        if not u or not p:
            self.lbl_status.config(text="Fields cannot be empty")
            return

        if self.auth.authenticate(u, p):
            role = self.auth.get_role(u)
            self.on_success(u, role)
        else:
            self.lbl_status.config(text="Invalid credentials")

class DashboardView(tk.Frame):
    """Main Application Dashboard"""
    def __init__(self, master, username, role, logout_callback):
        super().__init__(master, bg=Theme.COLORS["app_bg"])
        self.username = username
        self.role = role
        self.logout_cb = logout_callback
        self.data_service = DataService()
        self.place(relwidth=1, relheight=1)

        self.current_chart_mode = "trends"
        self.kpi_widgets = {}

        self.setup_layout()

    def setup_layout(self):
        c = Theme.COLORS

        # 1. TOP NAVIGATION BAR
        nav_bar = tk.Frame(self, bg=c["panel_bg"], height=60)
        nav_bar.pack(side="top", fill="x")
        nav_bar.pack_propagate(False)

        # Brand
        tk.Label(nav_bar, text="📚 Dream BOOKS", font=Theme.FONTS["h2"],
                 bg=c["panel_bg"], fg="white").pack(side="left", padx=20)

        # Navigation Menu
        menu_frame = tk.Frame(nav_bar, bg=c["panel_bg"])
        menu_frame.pack(side="left", padx=40)

        self.menu_buttons = {}
        menus = [
            ("Trends", "trends"),
            ("ISBN Analysis", "isbn"),
            ("Year by Lang", "stacked"),
            ("Authors", "authors"),
            ("Languages", "languages"),
            ("Publishers", "publishers")
        ]

        for text, mode in menus:
            btn = TopNavButton(menu_frame, text, lambda m=mode: self.switch_view(m))
            btn.pack(side="left", padx=2)
            self.menu_buttons[mode] = btn

        # Right Side (User & Actions)
        action_frame = tk.Frame(nav_bar, bg=c["panel_bg"])
        action_frame.pack(side="right", padx=20)

        self.load_data_button = ModernButton(action_frame, "📂 LOAD DATA", self.load_data, type="primary", tooltip="Import CSV file")
        self.load_data_button.pack(side="left", padx=10)

        user_lbl = tk.Label(action_frame, text=f"{self.username} ({self.role})",
                            bg=c["panel_bg"], fg=c["text_dim"], font=Theme.FONTS["body"])
        user_lbl.pack(side="left", padx=15)

        self.logout_button = ModernButton(action_frame, "LOGOUT", self.logout_cb, type="danger")
        self.logout_button.pack(side="left")

        # 2. MAIN CONTENT AREA
        content = tk.Frame(self, bg=c["app_bg"])
        content.pack(side="top", fill="both", expand=True, padx=30, pady=20)

        # Header
        self.lbl_title = tk.Label(content, text="Dashboard Overview", font=Theme.FONTS["h1"], bg=c["app_bg"], fg="white")
        self.lbl_title.pack(anchor="w", pady=(0, 20))

        # KPI Row
        kpi_container = tk.Frame(content, bg=c["app_bg"])
        kpi_container.pack(fill="x", pady=(0, 20))

        # KPI Placeholders
        kpis = [("Total Books", "0", "primary"), ("Unique Authors", "0", "accent"),
                ("Active Publishers", "0", "warning"), ("Missing ISBNs", "0", "danger")]

        for i, (title, val, col) in enumerate(kpis):
            k = KPICard(kpi_container, title, val, col)
            k.pack(side="left", fill="x", expand=True, padx=(0 if i==0 else 15))
            self.kpi_widgets[title] = k

        # 3. TABS (Notebook)
        self.notebook = ttk.Notebook(content)
        self.notebook.pack(fill="both", expand=True)

        # Tab 1: Charts
        self.tab_viz = tk.Frame(self.notebook, bg=c["card_bg"])
        self.notebook.add(self.tab_viz, text=" Visualizations ")

        # Tab 2: Data Grid
        self.tab_data = tk.Frame(self.notebook, bg=c["card_bg"])
        self.notebook.add(self.tab_data, text=" Raw Data Grid ")

        self.setup_data_grid()
        self.render_empty_chart()

    def setup_data_grid(self):
        """Initializes the Treeview with scrollbars and search"""

        # Search Bar
        tool_frame = tk.Frame(self.tab_data, bg=Theme.COLORS["card_bg"], pady=5)
        tool_frame.pack(fill="x", padx=5)

        tk.Label(tool_frame, text="Search:", bg=Theme.COLORS["card_bg"], fg="white").pack(side="left")
        self.search_var = tk.StringVar()
        self.search_var.trace("w", self.filter_grid)
        self.search_entry = ttk.Entry(tool_frame, textvariable=self.search_var)
        self.search_entry.pack(side="left", padx=5, fill="x", expand=True)

        # Grid
        grid_frame = tk.Frame(self.tab_data, bg=Theme.COLORS["card_bg"])
        grid_frame.pack(fill="both", expand=True)

        cols = ("title", "author", "year", "language", "publisher", "isbn", "bnb_id")

        # Scrollbars
        y_scroll = ttk.Scrollbar(grid_frame, orient="vertical")
        x_scroll = ttk.Scrollbar(grid_frame, orient="horizontal")

        self.tree = ttk.Treeview(grid_frame, columns=cols, show="headings",
                                 yscrollcommand=y_scroll.set, xscrollcommand=x_scroll.set)

        y_scroll.config(command=self.tree.yview)
        x_scroll.config(command=self.tree.xview)

        y_scroll.pack(side="right", fill="y")
        x_scroll.pack(side="bottom", fill="x")
        self.tree.pack(fill="both", expand=True)

        # Headers
        for col in cols:
            self.tree.heading(col, text=col.replace("_", " ").title(),
                              command=lambda c=col: self.sort_tree(c, False))
            self.tree.column(col, width=150, minwidth=100)

    # --- LOGIC & ACTIONS ---

    def load_data(self):
        file_path = filedialog.askopenfilename(title="Select Dataset",
                                             filetypes=[("CSV Files", "*.csv"), ("All Files", "*.*")])
        if not file_path: return

        try:
            # Load Data
            data = self.data_service.load_csv(file_path)

            # Update KPIs
            kpi_data = self.data_service.get_kpi_summary()
            for title, val, _ in kpi_data:
                if title in self.kpi_widgets:
                    self.kpi_widgets[title].update_val(val)

            # Update Grid
            self.populate_grid(data)

            # Update Chart
            self.switch_view(self.current_chart_mode)

            messagebox.showinfo("Import Successful", f"Successfully loaded {len(data)} records.")

        except Exception as e:
            logger.error(f"UI Load Error: {e}")
            messagebox.showerror("Import Failed", f"An error occurred:\n{str(e)}")

    def populate_grid(self, data):
        self.tree.delete(*self.tree.get_children())
        # Performance limit: first 2000 records
        for row in data[:2000]:
            self.tree.insert("", "end", values=(
                row['title'], row['author'], row['year'],
                row['language'], row['publisher'], row['isbn'], row['bnb_id']
            ))

    def filter_grid(self, *args):
        query = self.search_var.get().lower()
        if not self.data_service.cleaned_data: return

        self.tree.delete(*self.tree.get_children())
        count = 0
        for row in self.data_service.cleaned_data:
            if count > 2000: break
            # Check if query is in title or author
            if query in row['title'].lower() or query in row['author'].lower():
                self.tree.insert("", "end", values=(
                    row['title'], row['author'], row['year'],
                    row['language'], row['publisher'], row['isbn'], row['bnb_id']
                ))
                count += 1

    def sort_tree(self, col, reverse):
        l = [(self.tree.set(k, col), k) for k in self.tree.get_children('')]
        try:
            l.sort(key=lambda t: float(t[0]), reverse=reverse)
        except ValueError:
            l.sort(reverse=reverse)

        for index, (val, k) in enumerate(l):
            self.tree.move(k, '', index)

        self.tree.heading(col, command=lambda: self.sort_tree(col, not reverse))

    def switch_view(self, mode):
        """Handles switching between different chart views"""
        self.current_chart_mode = mode

        # Update Button Styles
        for m, btn in self.menu_buttons.items():
            if m == mode:
                btn.config(bg=Theme.COLORS["card_bg"], fg="white")
            else:
                btn.config(bg=Theme.COLORS["panel_bg"], fg=Theme.COLORS["text_dim"])

        if not self.data_service.cleaned_data:
            return

        # Titles
        titles = {
            "trends": "Publication Trends Over Time",
            "isbn": "ISBN Data Completeness Analysis",
            "stacked": "Publication Volume by Year & Language",
            "authors": "Top 5 Most Prolific Authors",
            "languages": "Language Distribution",
            "publishers": "Top 10 Active Publishers"
        }
        self.lbl_title.config(text=titles.get(mode, "Overview"))

        self.render_chart(mode)

    def render_empty_chart(self):
        for w in self.tab_viz.winfo_children(): w.destroy()
        tk.Label(self.tab_viz, text="Please load a dataset to begin analytics.",
                 bg=Theme.COLORS["card_bg"], fg=Theme.COLORS["text_dim"],
                 font=Theme.FONTS["h2"]).place(relx=0.5, rely=0.5, anchor="center")

    def render_chart(self, mode):
        for w in self.tab_viz.winfo_children(): w.destroy()

        if not MATPLOTLIB_AVAILABLE:
            tk.Label(self.tab_viz, text="Matplotlib is not installed.", bg="red").pack()
            return

        # Setup Figure
        fig = Figure(figsize=(10, 6), dpi=100)
        fig.patch.set_facecolor(Theme.COLORS["card_bg"])
        ax = fig.add_subplot(111)
        ax.set_facecolor(Theme.COLORS["card_bg"])

        # Global Styling
        c = Theme.COLORS
        ax.tick_params(colors="white", size=0)
        for spine in ax.spines.values(): spine.set_visible(False)
        ax.spines['bottom'].set_visible(True)
        ax.spines['bottom'].set_color(c["border"])
        ax.yaxis.grid(True, color=c["border"], linestyle='--', alpha=0.3)

        # --- DRAWING LOGIC ---

        if mode == "trends":
            d = self.data_service.get_trend_data()
            if d:
                x, y = list(d.keys()), list(d.values())
                ax.plot(x, y, color=c["primary"], linewidth=3, marker='o', markersize=6)
                ax.fill_between(x, y, color=c["primary"], alpha=0.1)
                ax.set_xlabel("Year", color="white")
                ax.set_ylabel("Books Published", color="white")

        elif mode == "isbn":
            d = self.data_service.get_isbn_status()
            if sum(d.values()) > 0:
                wedges, texts, autotexts = ax.pie(
                    d.values(),
                    labels=d.keys(),
                    autopct='%1.1f%%',
                    startangle=90,
                    pctdistance=0.85,
                    colors=[c["accent"], c["danger"]],
                    textprops={'color': "white", 'fontsize': 10, 'weight': 'bold'}
                )
                # Donut Circle
                ax.add_artist(plt.Circle((0,0), 0.70, fc=c["card_bg"]))
                ax.axis('equal')

        elif mode == "stacked":
            yrs, langs, mtx = self.data_service.get_year_language_matrix()

            if not yrs:
                ax.text(0.5, 0.5, "No Year-Language data available",
                        transform=ax.transAxes,
                        ha="center", va="center",
                        color="white", fontsize=14)
            else:
                bottom = np.zeros(len(yrs))
                colors = Theme.COLORS["chart_colors"]

                for i, lang in enumerate(langs):
                    values = [mtx[y].get(lang, 0) for y in yrs]
                    ax.bar(yrs, values,
                       bottom=bottom,
                       label=lang,
                       color=colors[i % len(colors)],
                       width=0.8)
                    bottom += np.array(values)

                ax.set_xlabel("Year", color="white")
                ax.set_ylabel("Number of Publications", color="white")
                ax.legend(facecolor=Theme.COLORS["card_bg"],
                          labelcolor="white",
                          framealpha=0.9,
                          loc='upper left')

        elif mode == "authors":
            d = self.data_service.get_top_authors()
            if d:
                y_pos = range(len(d))
                bars = ax.barh(y_pos, list(d.values()), color=c["accent"])
                ax.set_yticks(y_pos)
                ax.set_yticklabels(list(d.keys()))
                ax.invert_yaxis()
                ax.bar_label(bars, padding=5, color="white")

        elif mode == "languages":
            d = self.data_service.get_language_dist()
            if d:
                wedges, texts, autotexts = ax.pie(
                    d.values(), labels=d.keys(), autopct='%1.1f%%',
                    startangle=90, pctdistance=0.85,
                    colors=c["chart_colors"],
                    textprops={'color': "white"}
                )
                ax.add_artist(plt.Circle((0,0), 0.70, fc=c["card_bg"]))
                ax.axis('equal')

        elif mode == "publishers":
            d = self.data_service.get_publisher_stats()
            if d:
                ax.bar(list(d.keys()), list(d.values()), color=c["warning"])
                plt.setp(ax.get_xticklabels(), rotation=45, ha="right", rotation_mode="anchor")

        # Render Canvas
        canvas = FigureCanvasTkAgg(fig, master=self.tab_viz)
        canvas.draw()
        canvas.get_tk_widget().pack(fill="both", expand=True, padx=20, pady=20)

# 6. APP BOOTSTRAPPER
class App(tk.Tk):
    """Main Application Controller"""
    def __init__(self):
        super().__init__()

        self.title("Dream Book Shop Analytics Suite")
        self.geometry("1400x900")
        self.configure(bg=Theme.COLORS["app_bg"])

        # Load Theme
        Theme.configure_ttk_styles()

        # Init Services
        self.auth_service = AuthenticationService()

        # Start
        self.show_login()

    def show_login(self):
        self._clear_screen()
        self.login_view = LoginView(self, self.auth_service, self.on_login_success)

    def on_login_success(self, username, role):
        self.username = username
        self.role = role
        self.show_dashboard()

    def show_dashboard(self):
        self._clear_screen()
        self.dashboard_view = DashboardView(self, self.username, self.role, self.show_login)

    def _clear_screen(self):
        for widget in self.winfo_children():
            widget.destroy()

if __name__ == "__main__":
    app = App()
    app.mainloop()
