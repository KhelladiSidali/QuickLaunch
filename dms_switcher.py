"""
DMS Switcher – Page pour basculer entre les intégrations DMS.

Ce module fournit une classe DMSSwitcherPage qui s'intègre dans le
conteneur principal de l'interface (sidebar layout).
Utilise le dictionnaire centralisé config.json.
"""

import json
import os
import time
import threading
import tkinter as tk
from tkinter import ttk, messagebox

try:
    import requests
except ImportError:
    requests = None  # Géré à l'exécution avec un message d'erreur clair


DEFAULT_AUTH = {
    "token_url": "http://localhost:9190/connect/token",
    "client_id": "a1b563e8-7c25-4d03-ac19-a4a7250dc359",
    "client_secret": "57ae89c6-f8a0-4868-8c5d-0946825e9d10",
    "username": "admin",
    "password": "P@$$w0rd1234",
}

DEFAULT_VIEWER = {
    "viewer_url": "http://localhost:8081/VIEWER/api/integration",
}

DEFAULT_APPS = [
    {
        "name": "DMS .NET",
        "integration_id": 1,
        "urls": ["http://localhost:9191/VIEWER"],
    },
    {
        "name": "DMS Java",
        "integration_id": 1,
        "urls": ["http://localhost:8081/DMS/apis/"],
    },
]


# ─── Token manager ───────────────────────────────────────────────────────────
class TokenManager:
    """Gère le token Bearer avec renouvellement automatique."""

    def __init__(self, auth_cfg):
        self.auth_cfg = auth_cfg
        self._token = None
        self._expires_at = 0  # timestamp

    def get_token(self):
        """Retourne un token valide, en le régénérant si nécessaire."""
        if self._token and time.time() < self._expires_at - 30:
            return self._token
        return self._refresh_token()

    def _refresh_token(self):
        if requests is None:
            raise RuntimeError("Le module 'requests' n'est pas installé.")
        response = requests.post(
            self.auth_cfg["token_url"],
            data={
                "client_id": self.auth_cfg["client_id"],
                "client_secret": self.auth_cfg["client_secret"],
                "scope": "IdentityServerApi",
                "grant_type": "password",
                "username": self.auth_cfg["username"],
                "password": self.auth_cfg["password"],
            },
            timeout=10,
        )
        response.raise_for_status()
        data = response.json()
        self._token = data["access_token"]
        self._expires_at = time.time() + data.get("expires_in", 3600)
        return self._token

    def invalidate(self):
        self._token = None
        self._expires_at = 0


# ─── DMS API client ──────────────────────────────────────────────────────────
class DMSClient:
    """Encapsule les appels REST vers le Viewer."""

    def __init__(self, token_manager, viewer_url):
        self.token_manager = token_manager
        self.viewer_url = viewer_url

    def _headers(self):
        return {
            "Authorization": f"Bearer {self.token_manager.get_token()}",
            "Content-Type": "application/json",
        }

    def get_integrations(self):
        """GET /api/integration – retourne la liste des intégrations."""
        r = requests.get(self.viewer_url, headers=self._headers(), timeout=10)
        r.raise_for_status()
        return r.json()

    def update_integration(self, integration_id, name, new_url, client_id="6a758e2e-8ce8-4a75-92ef-8ea93f4b9491"):
        """PUT /api/integration/{id} – met à jour l'URL de l'intégration."""
        body = {
            "clientId": client_id,
            "name": name,
            "id": integration_id,
            "rootURL": new_url,
        }
        r = requests.put(
            f"{self.viewer_url}/{integration_id}",
            json=body,
            headers=self._headers(),
            timeout=10,
        )
        r.raise_for_status()
        return r


# ─── Page UI ─────────────────────────────────────────────────────────────────
class DMSSwitcherPage(tk.Frame):
    """
    Page complète « DMS Switcher » à insérer dans le conteneur de contenu.
    Utilise le dictionnaire centralisé config_data.
    """

    def __init__(self, parent, config_data, save_callback, **kwargs):
        """
        :param parent: Widget parent
        :param config_data: Référence au dictionnaire centralisé complet
        :param save_callback: Fonction pour sauvegarder config_data sur disque
        """
        super().__init__(parent, **kwargs)
        self.config_data = config_data
        self.save_callback = save_callback

        # Initialiser la section dms_switcher si absente
        dms = self.config_data.setdefault("dms_switcher", {
            "auth": DEFAULT_AUTH,
            "viewer": DEFAULT_VIEWER,
            "apps": DEFAULT_APPS,
        })
        dms.setdefault("auth", DEFAULT_AUTH)
        dms.setdefault("viewer", DEFAULT_VIEWER)
        dms.setdefault("apps", DEFAULT_APPS)

        self.token_manager = TokenManager(dms["auth"])
        self.client = DMSClient(
            self.token_manager,
            dms["viewer"]["viewer_url"],
        )
        self.current_dms_url = None

        self._build_ui()
        self.after(200, self.refresh_status)

    @property
    def dms_config(self):
        return self.config_data["dms_switcher"]

    @property
    def apps(self):
        return self.dms_config["apps"]

    # ── Construction de l'interface ──────────────────────────────────────────
    def _build_ui(self):
        # Titre
        tk.Label(self, text="DMS Switcher", font=("Arial", 16, "bold")).pack(pady=10)

        # Barre d'erreur (cachée par défaut)
        self.error_var = tk.StringVar()
        self.error_label = tk.Label(
            self, textvariable=self.error_var, fg="red", font=("Arial", 9),
            wraplength=900, justify="left",
        )

        # Frame scrollable pour la table des applications
        frame_container = tk.Frame(self)
        frame_container.pack(fill="both", expand=True, padx=20)

        self.canvas = tk.Canvas(frame_container)
        scrollbar = ttk.Scrollbar(frame_container, orient="vertical", command=self.canvas.yview)
        self.scroll_frame = tk.Frame(self.canvas)

        self.scroll_frame.bind(
            "<Configure>",
            lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")),
        )
        self.canvas.create_window((0, 0), window=self.scroll_frame, anchor="nw")
        self.canvas.configure(yscrollcommand=scrollbar.set)

        self.canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        # Boutons d'action en bas
        btn_frame = tk.Frame(self)
        btn_frame.pack(pady=10)

        tk.Button(
            btn_frame, text="Rafraichir", command=self.refresh_status, width=18,
        ).grid(row=0, column=0, padx=5)
        tk.Button(
            btn_frame, text="Ajouter", command=self._open_add_dialog, width=18,
            bg="blue", fg="white",
        ).grid(row=0, column=1, padx=5)
        tk.Button(
            btn_frame, text="Modifier", command=self._open_edit_dialog, width=18,
        ).grid(row=0, column=2, padx=5)
        tk.Button(
            btn_frame, text="Supprimer", command=self._delete_selected, width=18,
            bg="red", fg="white",
        ).grid(row=0, column=3, padx=5)

        # Construire la table initiale
        self._rebuild_table()

    # ── Table ────────────────────────────────────────────────────────────────
    def _rebuild_table(self):
        for widget in self.scroll_frame.winfo_children():
            widget.destroy()

        headers = ["", "Nom", "Integration", "URLs", "Statut", ""]
        widths = [3, 15, 10, 40, 12, 12]
        for col, (h, w) in enumerate(zip(headers, widths)):
            tk.Label(
                self.scroll_frame, text=h, font=("Arial", 10, "bold"),
                width=w, anchor="w",
            ).grid(row=0, column=col, padx=5, pady=5)

        self.check_vars = []
        self.activate_buttons = []

        for i, app in enumerate(self.apps):
            self._add_app_row(i, app)

    def _add_app_row(self, i, app):
        var = tk.BooleanVar(value=False)
        self.check_vars.append(var)

        cb = tk.Checkbutton(self.scroll_frame, variable=var)
        cb.grid(row=i + 1, column=0, padx=5)

        tk.Label(
            self.scroll_frame, text=app["name"], width=15, anchor="w",
        ).grid(row=i + 1, column=1, padx=5, pady=3)

        tk.Label(
            self.scroll_frame, text=str(app.get("integration_id", "")), width=10, anchor="w",
        ).grid(row=i + 1, column=2, padx=5, pady=3)

        urls_text = "\n".join(app.get("urls", []))
        tk.Label(
            self.scroll_frame, text=urls_text, width=40, anchor="w", justify="left",
        ).grid(row=i + 1, column=3, padx=5, pady=3)

        # Statut
        is_active = self._is_app_active(app)
        if is_active:
            status_text = "Actif"
            status_fg = "green"
        else:
            status_text = "Inactif"
            status_fg = "gray"

        tk.Label(
            self.scroll_frame, text=status_text, fg=status_fg, width=12, anchor="w",
        ).grid(row=i + 1, column=4, padx=5, pady=3)

        # Bouton Activer
        btn = tk.Button(
            self.scroll_frame,
            text="Activer" if not is_active else "Actif",
            width=10,
            bg="green" if not is_active else "gray",
            fg="white",
            state="normal" if not is_active else "disabled",
            command=lambda idx=i: self._activate_app(idx),
        )
        btn.grid(row=i + 1, column=5, padx=5, pady=3)
        self.activate_buttons.append(btn)

    def _is_app_active(self, app):
        """Vérifie si l'une des URLs de l'application correspond à l'URL active."""
        if self.current_dms_url is None:
            return False
        return self.current_dms_url in app.get("urls", [])

    # ── Erreurs ──────────────────────────────────────────────────────────────
    def _show_error(self, msg):
        self.error_var.set(f"Erreur : {msg}")
        self.error_label.pack(pady=(0, 5), padx=20, anchor="w")

    def _clear_error(self):
        self.error_var.set("")
        self.error_label.pack_forget()

    # ── Rafraîchir le statut (appel réseau en thread) ────────────────────────
    def refresh_status(self):
        """Interroge le serveur pour connaître l'URL DMS active et rafraîchit la table."""
        self._clear_error()

        def _fetch():
            try:
                integrations = self.client.get_integrations()
                dms = next((i for i in integrations if i["name"] == "DMS"), None)
                if dms:
                    self.current_dms_url = dms.get("rootURL")
                else:
                    self.current_dms_url = None
                self.after(0, self._rebuild_table)
            except Exception as e:
                self.after(0, lambda: self._show_error(str(e)))

        threading.Thread(target=_fetch, daemon=True).start()

    # ── Activer une application ──────────────────────────────────────────────
    def _activate_app(self, idx):
        app = self.apps[idx]
        if not app.get("urls"):
            messagebox.showwarning("Attention", "Aucune URL configuree pour cette application.", parent=self)
            return

        url_to_set = app["urls"][0]
        integration_id = app.get("integration_id", 1)
        name = app["name"]
        self._clear_error()

        def _do_activate():
            try:
                self.client.update_integration(integration_id, "DMS", url_to_set)
                self.current_dms_url = url_to_set
                self.after(0, self._rebuild_table)
                self.after(0, lambda: messagebox.showinfo(
                    "Succes", f"{name} active avec succes -> {url_to_set}",
                ))
            except Exception as e:
                self.after(0, lambda: self._show_error(f"Activation echouee : {e}"))

        threading.Thread(target=_do_activate, daemon=True).start()

    # ── CRUD : Ajouter ───────────────────────────────────────────────────────
    def _open_add_dialog(self):
        dialog = tk.Toplevel(self)
        dialog.title("Ajouter une application DMS")
        dialog.geometry("550x220")
        dialog.resizable(False, False)
        dialog.grab_set()

        tk.Label(dialog, text="Nom", anchor="w", width=15).grid(row=0, column=0, padx=10, pady=8)
        name_entry = tk.Entry(dialog, width=40)
        name_entry.grid(row=0, column=1, padx=10, pady=8)

        tk.Label(dialog, text="ID Integration", anchor="w", width=15).grid(row=1, column=0, padx=10, pady=8)
        id_entry = tk.Entry(dialog, width=40)
        id_entry.insert(0, "1")
        id_entry.grid(row=1, column=1, padx=10, pady=8)

        tk.Label(dialog, text="URLs (une par ligne)", anchor="w", width=15).grid(row=2, column=0, padx=10, pady=8, sticky="n")
        urls_text = tk.Text(dialog, width=40, height=3)
        urls_text.grid(row=2, column=1, padx=10, pady=8)

        def confirm():
            n = name_entry.get().strip()
            iid = id_entry.get().strip()
            raw_urls = urls_text.get("1.0", "end").strip()

            if not n or not iid or not raw_urls:
                messagebox.showwarning("Attention", "Tous les champs sont obligatoires !", parent=dialog)
                return
            try:
                iid = int(iid)
            except ValueError:
                messagebox.showwarning("Attention", "L'ID integration doit etre un nombre entier.", parent=dialog)
                return

            urls = [u.strip() for u in raw_urls.splitlines() if u.strip()]
            new_app = {"name": n, "integration_id": iid, "urls": urls}
            self.apps.append(new_app)
            self.save_callback()
            self._rebuild_table()
            dialog.destroy()

        tk.Button(dialog, text="Confirmer", command=confirm, bg="green", fg="white", width=15).grid(row=3, column=0, padx=10, pady=10)
        tk.Button(dialog, text="Annuler", command=dialog.destroy, width=15).grid(row=3, column=1, padx=10, pady=10)

    # ── CRUD : Modifier ──────────────────────────────────────────────────────
    def _open_edit_dialog(self):
        selected = [i for i, v in enumerate(self.check_vars) if v.get()]
        if len(selected) != 1:
            messagebox.showwarning("Attention", "Veuillez selectionner exactement une application a modifier.", parent=self)
            return
        idx = selected[0]
        app = self.apps[idx]

        dialog = tk.Toplevel(self)
        dialog.title("Modifier une application DMS")
        dialog.geometry("550x220")
        dialog.resizable(False, False)
        dialog.grab_set()

        tk.Label(dialog, text="Nom", anchor="w", width=15).grid(row=0, column=0, padx=10, pady=8)
        name_entry = tk.Entry(dialog, width=40)
        name_entry.insert(0, app["name"])
        name_entry.grid(row=0, column=1, padx=10, pady=8)

        tk.Label(dialog, text="ID Integration", anchor="w", width=15).grid(row=1, column=0, padx=10, pady=8)
        id_entry = tk.Entry(dialog, width=40)
        id_entry.insert(0, str(app.get("integration_id", 1)))
        id_entry.grid(row=1, column=1, padx=10, pady=8)

        tk.Label(dialog, text="URLs (une par ligne)", anchor="w", width=15).grid(row=2, column=0, padx=10, pady=8, sticky="n")
        urls_text = tk.Text(dialog, width=40, height=3)
        urls_text.insert("1.0", "\n".join(app.get("urls", [])))
        urls_text.grid(row=2, column=1, padx=10, pady=8)

        def confirm():
            n = name_entry.get().strip()
            iid = id_entry.get().strip()
            raw_urls = urls_text.get("1.0", "end").strip()

            if not n or not iid or not raw_urls:
                messagebox.showwarning("Attention", "Tous les champs sont obligatoires !", parent=dialog)
                return
            try:
                iid = int(iid)
            except ValueError:
                messagebox.showwarning("Attention", "L'ID integration doit etre un nombre entier.", parent=dialog)
                return

            urls = [u.strip() for u in raw_urls.splitlines() if u.strip()]
            self.apps[idx] = {"name": n, "integration_id": iid, "urls": urls}
            self.save_callback()
            self._rebuild_table()
            dialog.destroy()

        tk.Button(dialog, text="Sauvegarder", command=confirm, bg="green", fg="white", width=15).grid(row=3, column=0, padx=10, pady=10)
        tk.Button(dialog, text="Annuler", command=dialog.destroy, width=15).grid(row=3, column=1, padx=10, pady=10)

    # ── CRUD : Supprimer ─────────────────────────────────────────────────────
    def _delete_selected(self):
        selected = [i for i, v in enumerate(self.check_vars) if v.get()]
        if not selected:
            messagebox.showwarning("Attention", "Aucune application selectionnee !", parent=self)
            return

        count = len(selected)
        if not messagebox.askyesno(
            "Confirmer",
            f"Voulez-vous vraiment supprimer {count} application(s) ?",
            parent=self,
        ):
            return

        for i in sorted(selected, reverse=True):
            del self.apps[i]

        self.save_callback()
        self._rebuild_table()
        messagebox.showinfo("Succes", f"{count} application(s) supprimee(s).", parent=self)
