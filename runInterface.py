import subprocess
import json
import tkinter as tk
from tkinter import ttk, messagebox
import sys
import os

from dms_switcher import DMSSwitcherPage
from token_generator import TokenGeneratorPage


# Support PyInstaller: si lancé en tant qu'exe, utiliser le dossier de l'exe
if getattr(sys, 'frozen', False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.path.join(BASE_DIR, "config.json")


# ─── Configuration centralisée ───────────────────────────────────────────────
def load_config():
    """Charge la configuration centralisée depuis config.json."""
    if not os.path.exists(CONFIG_FILE):
        config = {
            "quicklaunch": [],
            "dms_switcher": {
                "auth": {
                    "token_url": "http://localhost:9190/connect/token",
                    "client_id": "a1b563e8-7c25-4d03-ac19-a4a7250dc359",
                    "client_secret": "57ae89c6-f8a0-4868-8c5d-0946825e9d10",
                    "username": "admin",
                    "password": "P@$$w0rd1234",
                },
                "viewer": {
                    "viewer_url": "http://localhost:8081/VIEWER/api/integration",
                },
                "apps": [],
            },
            "token_generator": {
                "token_url": "http://localhost:9190/connect/token",
                "username": "admin",
                "password": "P@$$w0rd1234",
                "scope": "IdentityServerApi",
                "grant_type": "password",
                "apps": [],
            },
        }
        save_config(config)
        return config
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return {"quicklaunch": [], "dms_switcher": {"auth": {}, "viewer": {}, "apps": []}, "token_generator": {"apps": []}}


def save_config(config):
    """Sauvegarde la configuration centralisée dans config.json."""
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=4, ensure_ascii=False)


class QuickLaunch:
    def __init__(self):
        self.programs = []

    def add(self, name, dossier, cmd):
        self.programs.append({'name': name, 'dossier': dossier, 'cmd': cmd})

    def run(self, selected):
        """
        Lance uniquement les programmes sélectionnés,
        chacun dans un onglet séparé de la même fenêtre Windows Terminal.
        """
        tabs = []
        for prog in selected:
            tabs.append(
                f'--title "{prog["name"]}" cmd /k "cd /d {prog["dossier"]} && {prog["cmd"]}"'
            )
        commande = 'wt ' + ' ; new-tab '.join(tabs)
        subprocess.Popen(commande, creationflags=subprocess.CREATE_NEW_CONSOLE)


class App:
    # Couleurs du thème sidebar
    SIDEBAR_BG = "#2c3e50"
    SIDEBAR_FG = "#ecf0f1"
    SIDEBAR_ACTIVE_BG = "#3498db"
    SIDEBAR_HOVER_BG = "#34495e"
    CONTENT_BG = "#f5f6fa"

    def __init__(self, root):
        self.root = root
        self.root.title("QuickLaunch")
        self.root.geometry("1200x600")
        self.root.configure(bg=self.CONTENT_BG)

        self.launcher = QuickLaunch()
        self.checkboxes = []
        self.check_vars = []
        self.status_labels = []
        self.edit_mode = False

        # Chargement de la configuration centralisée
        self.config_data = load_config()
        self.data = self.config_data.setdefault("quicklaunch", [])

        # Charger les programmes dans le launcher
        for prog in self.data:
            self.launcher.add(prog['name'], prog['dossier'], prog['cmd'])

        # --- Layout principal : sidebar + contenu ---
        self.main_frame = tk.Frame(self.root)
        self.main_frame.pack(fill="both", expand=True)

        # Sidebar
        self._build_sidebar()

        # Zone de contenu
        self.content_frame = tk.Frame(self.main_frame, bg=self.CONTENT_BG)
        self.content_frame.pack(side="left", fill="both", expand=True)

        # Dictionnaire des pages
        self.pages = {}
        self.current_page = None

        # Créer les pages
        self._create_pages()

        # Afficher la première page
        self.show_page("quicklaunch")

    def _build_sidebar(self):
        """Construit la barre latérale de navigation."""
        sidebar = tk.Frame(self.main_frame, bg=self.SIDEBAR_BG, width=200)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        # Titre de l'application dans la sidebar
        title_frame = tk.Frame(sidebar, bg=self.SIDEBAR_BG)
        title_frame.pack(fill="x", pady=(20, 30))
        tk.Label(
            title_frame, text="QuickLaunch", font=("Arial", 14, "bold"),
            bg=self.SIDEBAR_BG, fg=self.SIDEBAR_FG,
        ).pack(padx=15)

        # Séparateur
        sep = tk.Frame(sidebar, bg="#7f8c8d", height=1)
        sep.pack(fill="x", padx=15, pady=(0, 15))

        # Boutons de navigation
        self.nav_buttons = {}
        nav_items = [
            ("quicklaunch", "QuickLaunch"),
            ("dms_switcher", "DMS Switcher"),
            ("token_generator", "Token Generator"),
        ]

        for key, label in nav_items:
            btn_frame = tk.Frame(sidebar, bg=self.SIDEBAR_BG)
            btn_frame.pack(fill="x", padx=10, pady=2)

            btn = tk.Label(
                btn_frame, text=f"  {label}", font=("Arial", 11),
                bg=self.SIDEBAR_BG, fg=self.SIDEBAR_FG,
                anchor="w", padx=10, pady=8, cursor="hand2",
            )
            btn.pack(fill="x")

            # Événements hover et clic
            btn.bind("<Enter>", lambda e, b=btn, k=key: self._on_hover(b, k))
            btn.bind("<Leave>", lambda e, b=btn, k=key: self._on_leave(b, k))
            btn.bind("<Button-1>", lambda e, k=key: self.show_page(k))

            self.nav_buttons[key] = btn

    def _on_hover(self, btn, key):
        if self.current_page != key:
            btn.configure(bg=self.SIDEBAR_HOVER_BG)

    def _on_leave(self, btn, key):
        if self.current_page != key:
            btn.configure(bg=self.SIDEBAR_BG)

    def _update_nav_highlight(self, active_key):
        """Met à jour la surbrillance du bouton actif dans la sidebar."""
        for key, btn in self.nav_buttons.items():
            if key == active_key:
                btn.configure(bg=self.SIDEBAR_ACTIVE_BG, font=("Arial", 11, "bold"))
            else:
                btn.configure(bg=self.SIDEBAR_BG, font=("Arial", 11))

    def _create_pages(self):
        """Crée toutes les pages de contenu."""
        # Page QuickLaunch
        ql_frame = tk.Frame(self.content_frame, bg=self.CONTENT_BG)
        self.pages["quicklaunch"] = ql_frame
        self._build_quicklaunch_ui(ql_frame)

        # Page DMS Switcher (utilise le dictionnaire centralisé)
        dms_frame = DMSSwitcherPage(
            self.content_frame,
            config_data=self.config_data,
            save_callback=self._save_config,
        )
        self.pages["dms_switcher"] = dms_frame

        # Page Token Generator
        token_frame = TokenGeneratorPage(
            self.content_frame,
            config_data=self.config_data,
            save_callback=self._save_config,
        )
        self.pages["token_generator"] = token_frame

    def show_page(self, page_key):
        """Affiche la page demandée et cache les autres."""
        if self.current_page == page_key:
            return

        # Cacher la page actuelle
        if self.current_page and self.current_page in self.pages:
            self.pages[self.current_page].pack_forget()

        # Afficher la nouvelle page
        self.pages[page_key].pack(fill="both", expand=True)
        self.current_page = page_key
        self._update_nav_highlight(page_key)

    def _save_config(self):
        """Sauvegarde la configuration centralisée."""
        save_config(self.config_data)

    # ── QuickLaunch : interface ──────────────────────────────────────────────
    def _build_quicklaunch_ui(self, parent):
        """Construit l'interface de la page QuickLaunch."""
        # --- Titre ---
        tk.Label(parent, text="QuickLaunch", font=("Arial", 16, "bold"), bg=self.CONTENT_BG).pack(pady=10)

        # --- Frame scrollable ---
        frame_container = tk.Frame(parent)
        frame_container.pack(fill="both", expand=True, padx=20)

        canvas = tk.Canvas(frame_container)
        scrollbar = ttk.Scrollbar(frame_container, orient="vertical", command=canvas.yview)
        self.scroll_frame = tk.Frame(canvas)

        self.scroll_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=self.scroll_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)

        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        # --- En-têtes ---
        headers = ["", "Nom", "Status", "Dossier", "Commande"]
        widths = [3, 15, 12, 35, 40]
        for col, (h, w) in enumerate(zip(headers, widths)):
            tk.Label(self.scroll_frame, text=h, font=("Arial", 10, "bold"), width=w, anchor="w").grid(row=0, column=col, padx=5, pady=5)

        # --- Lignes de programmes ---
        self.name_entries = []
        self.dossier_entries = []
        self.cmd_entries = []

        for i, prog in enumerate(self.data):
            self._add_program_row(i, prog)

        # --- Boutons ---
        btn_frame = tk.Frame(parent)
        btn_frame.pack(pady=10)

        tk.Button(btn_frame, text="Tout selectionner", command=self.select_all, width=18).grid(row=0, column=0, padx=5)
        tk.Button(btn_frame, text="Tout deselectionner", command=self.deselect_all, width=18).grid(row=0, column=1, padx=5)
        self.edit_btn = tk.Button(btn_frame, text="Modifier", command=self.toggle_edit, width=18)
        self.edit_btn.grid(row=0, column=2, padx=5)
        self.save_btn = tk.Button(btn_frame, text="Sauvegarder", command=self.save_data, width=18, state="disabled")
        self.save_btn.grid(row=0, column=3, padx=5)
        tk.Button(btn_frame, text="Ajouter", command=self.open_add_dialog, width=18, bg="blue", fg="white").grid(row=0, column=4, padx=5)
        tk.Button(btn_frame, text="Supprimer", command=self.delete_selected, width=18, bg="red", fg="white").grid(row=0, column=5, padx=5)
        tk.Button(btn_frame, text="Lancer", command=self.launch, width=18, bg="green", fg="white").grid(row=0, column=6, padx=5)

    def _add_program_row(self, i, prog):
        """Ajoute une ligne de programme dans le tableau."""
        var = tk.BooleanVar(value=False)
        self.check_vars.append(var)

        cb = tk.Checkbutton(self.scroll_frame, variable=var)
        cb.grid(row=i+1, column=0, padx=5)
        self.checkboxes.append(cb)

        # Nom
        name_entry = tk.Entry(self.scroll_frame, width=15)
        name_entry.insert(0, prog['name'])
        name_entry.config(state="readonly")
        name_entry.grid(row=i+1, column=1, padx=5, pady=3)
        self.name_entries.append(name_entry)

        # Status
        status_label = tk.Label(self.scroll_frame, text="Inactif", fg="gray", width=12, anchor="w")
        status_label.grid(row=i+1, column=2, padx=5, pady=3)
        self.status_labels.append(status_label)

        # Dossier
        dossier_entry = tk.Entry(self.scroll_frame, width=35)
        dossier_entry.insert(0, prog['dossier'])
        dossier_entry.config(state="readonly")
        dossier_entry.grid(row=i+1, column=3, padx=5, pady=3)
        self.dossier_entries.append(dossier_entry)

        # Commande
        cmd_entry = tk.Entry(self.scroll_frame, width=70)
        cmd_entry.insert(0, prog['cmd'])
        cmd_entry.config(state="readonly")
        cmd_entry.grid(row=i+1, column=4, padx=5, pady=3)
        self.cmd_entries.append(cmd_entry)

    def save_data(self):
        """Sauvegarde les modifications dans le fichier config.json."""
        for i, prog in enumerate(self.data):
            prog['name'] = self.name_entries[i].get()
            prog['dossier'] = self.dossier_entries[i].get()
            prog['cmd'] = self.cmd_entries[i].get()
        # Mettre à jour aussi le launcher
        self.launcher.programs = [dict(p) for p in self.data]
        self._save_config()
        messagebox.showinfo("Succes", "Donnees sauvegardees !")
        self.toggle_edit()

    def open_add_dialog(self):
        """Ouvre une fenêtre pour ajouter un nouveau programme."""
        dialog = tk.Toplevel(self.root)
        dialog.title("Ajouter un programme")
        dialog.geometry("500x180")
        dialog.resizable(False, False)
        dialog.grab_set()

        fields = [("Nom", 20), ("Dossier", 50), ("Commande", 50)]
        entries = []

        for row, (label, width) in enumerate(fields):
            tk.Label(dialog, text=label, anchor="w", width=10).grid(row=row, column=0, padx=10, pady=8)
            entry = tk.Entry(dialog, width=width)
            entry.grid(row=row, column=1, padx=10, pady=8)
            entries.append(entry)

        def confirm():
            name = entries[0].get().strip()
            dossier = entries[1].get().strip()
            cmd = entries[2].get().strip()

            if not name or not dossier or not cmd:
                messagebox.showwarning("Attention", "Tous les champs sont obligatoires !", parent=dialog)
                return

            new_prog = {'name': name, 'dossier': dossier, 'cmd': cmd}
            self.data.append(new_prog)
            self.launcher.add(name, dossier, cmd)

            try:
                self._save_config()
            except Exception as e:
                messagebox.showerror("Erreur de sauvegarde", f"Impossible d'ecrire dans config.json : {e}")
                return

            i = len(self.data) - 1
            self._add_program_row(i, new_prog)
            dialog.destroy()

        tk.Button(dialog, text="Confirmer", command=confirm, bg="green", fg="white", width=15).grid(row=3, column=0, padx=10, pady=10)
        tk.Button(dialog, text="Annuler", command=dialog.destroy, width=15).grid(row=3, column=1, padx=10, pady=10)

    def select_all(self):
        for var in self.check_vars:
            var.set(True)

    def deselect_all(self):
        for var in self.check_vars:
            var.set(False)

    def delete_selected(self):
        """Supprime les programmes sélectionnés avec confirmation."""
        selected_indices = [i for i, var in enumerate(self.check_vars) if var.get()]

        if not selected_indices:
            messagebox.showwarning("Attention", "Aucun programme selectionne !")
            return

        count = len(selected_indices)
        confirm = messagebox.askyesno("Confirmer", f"Voulez-vous vraiment supprimer {count} programme(s) selectionne(s) ?")
        if not confirm:
            return

        for i in sorted(selected_indices, reverse=True):
            del self.data[i]
            del self.check_vars[i]
            del self.checkboxes[i]
            del self.name_entries[i]
            del self.dossier_entries[i]
            del self.cmd_entries[i]
            del self.status_labels[i]
            if i < len(self.launcher.programs):
                del self.launcher.programs[i]

        self._save_config()
        self.rebuild_table()
        messagebox.showinfo("Succes", f"{count} programme(s) supprime(s) !")

    def rebuild_table(self):
        """Reconstruit le tableau après une suppression."""
        for widget in self.scroll_frame.winfo_children():
            widget.destroy()

        self.checkboxes = []
        self.name_entries = []
        self.dossier_entries = []
        self.cmd_entries = []
        self.status_labels = []

        headers = ["", "Nom", "Status", "Dossier", "Commande"]
        widths = [3, 15, 12, 35, 40]
        for col, (h, w) in enumerate(zip(headers, widths)):
            tk.Label(self.scroll_frame, text=h, font=("Arial", 10, "bold"), width=w, anchor="w").grid(row=0, column=col, padx=5, pady=5)

        for i, prog in enumerate(self.data):
            self._add_program_row(i, prog)

    def toggle_edit(self):
        self.edit_mode = not self.edit_mode
        state = "normal" if self.edit_mode else "readonly"
        for entry in self.name_entries + self.dossier_entries + self.cmd_entries:
            entry.config(state=state)
        self.edit_btn.config(text="Annuler" if self.edit_mode else "Modifier")
        self.save_btn.config(state="normal" if self.edit_mode else "disabled")

    def launch(self):
        """Lance les programmes sélectionnés et met à jour leur status."""
        selected = []
        for i, var in enumerate(self.check_vars):
            if var.get():
                selected.append(self.data[i])
                self.status_labels[i].config(text="Actif", fg="green")
            else:
                self.status_labels[i].config(text="Inactif", fg="gray")

        if not selected:
            messagebox.showwarning("Attention", "Aucun programme selectionne !")
            return

        self.launcher.run(selected)


# ---- Lancement ----
if __name__ == "__main__":
    root = tk.Tk()
    app = App(root)
    root.mainloop()
