"""
Token Generator – Page pour générer des tokens Bearer pour les applications.

Ce module fournit une classe TokenGeneratorPage qui s'intègre dans le
conteneur principal de l'interface (sidebar layout).
CRUD complet sur les applications (client_id, client_secret).
Affichage du Bearer token et de la date/heure d'expiration.
"""

import threading
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime, timedelta

try:
    import requests
except ImportError:
    requests = None


class TokenGeneratorPage(tk.Frame):
    """
    Page complète « Token Generator » avec CRUD sur les applications
    et génération de tokens Bearer.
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

        self.check_vars = []
        self._build_ui()

    @property
    def token_config(self):
        return self.config_data.setdefault("token_generator", {
            "token_url": "http://localhost:9190/connect/token",
            "username": "admin",
            "password": "P@$$w0rd1234",
            "scope": "IdentityServerApi",
            "grant_type": "password",
            "apps": []
        })

    @property
    def apps(self):
        return self.token_config.setdefault("apps", [])

    # ── Construction de l'interface ──────────────────────────────────────────
    def _build_ui(self):
        # Titre
        tk.Label(self, text="Token Generator", font=("Arial", 16, "bold")).pack(pady=10)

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

        # --- Zone de résultat du token ---
        result_frame = tk.LabelFrame(self, text="Resultat", font=("Arial", 10, "bold"), padx=10, pady=10)
        result_frame.pack(fill="x", padx=20, pady=(5, 5))

        # Bearer token
        tk.Label(result_frame, text="Bearer Token :", anchor="w", font=("Arial", 9, "bold")).grid(
            row=0, column=0, sticky="w", padx=5, pady=3
        )
        self.bearer_var = tk.StringVar()
        bearer_entry = tk.Entry(result_frame, textvariable=self.bearer_var, width=90, state="readonly")
        bearer_entry.grid(row=0, column=1, padx=5, pady=3, sticky="w")

        tk.Button(result_frame, text="Copier", command=self._copy_bearer, width=8).grid(
            row=0, column=2, padx=5, pady=3
        )

        # Date d'expiration
        tk.Label(result_frame, text="Expire le :", anchor="w", font=("Arial", 9, "bold")).grid(
            row=1, column=0, sticky="w", padx=5, pady=3
        )
        self.expiry_var = tk.StringVar()
        tk.Entry(result_frame, textvariable=self.expiry_var, width=40, state="readonly").grid(
            row=1, column=1, padx=5, pady=3, sticky="w"
        )

        # Boutons d'action en bas
        btn_frame = tk.Frame(self)
        btn_frame.pack(pady=10)

        tk.Button(
            btn_frame, text="Generer Token", command=self._generate_token_for_selected, width=18,
            bg="green", fg="white",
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

        headers = ["", "Nom", "Client ID", "Client Secret"]
        widths = [3, 15, 35, 35]
        for col, (h, w) in enumerate(zip(headers, widths)):
            tk.Label(
                self.scroll_frame, text=h, font=("Arial", 10, "bold"),
                width=w, anchor="w",
            ).grid(row=0, column=col, padx=5, pady=5)

        self.check_vars = []
        for i, app in enumerate(self.apps):
            self._add_app_row(i, app)

    def _add_app_row(self, i, app):
        var = tk.BooleanVar(value=False)
        self.check_vars.append(var)

        cb = tk.Checkbutton(self.scroll_frame, variable=var)
        cb.grid(row=i + 1, column=0, padx=5)

        tk.Label(
            self.scroll_frame, text=app.get("name", ""), width=15, anchor="w",
        ).grid(row=i + 1, column=1, padx=5, pady=3)

        tk.Label(
            self.scroll_frame, text=app.get("client_id", ""), width=35, anchor="w",
        ).grid(row=i + 1, column=2, padx=5, pady=3)

        # Masquer le secret partiellement
        secret = app.get("client_secret", "")
        masked = secret[:8] + "..." if len(secret) > 8 else secret
        tk.Label(
            self.scroll_frame, text=masked, width=35, anchor="w",
        ).grid(row=i + 1, column=3, padx=5, pady=3)

    # ── Erreurs ──────────────────────────────────────────────────────────────
    def _show_error(self, msg):
        self.error_var.set(f"Erreur : {msg}")
        self.error_label.pack(pady=(0, 5), padx=20, anchor="w")

    def _clear_error(self):
        self.error_var.set("")
        self.error_label.pack_forget()

    # ── Copier le bearer ─────────────────────────────────────────────────────
    def _copy_bearer(self):
        bearer = self.bearer_var.get()
        if bearer:
            self.clipboard_clear()
            self.clipboard_append(bearer)
            messagebox.showinfo("Copie", "Bearer token copie dans le presse-papiers.", parent=self)
        else:
            messagebox.showwarning("Attention", "Aucun token a copier.", parent=self)

    # ── Génération de token ──────────────────────────────────────────────────
    def _generate_token_for_selected(self):
        selected = [i for i, v in enumerate(self.check_vars) if v.get()]
        if len(selected) != 1:
            messagebox.showwarning(
                "Attention",
                "Veuillez selectionner exactement une application pour generer le token.",
                parent=self,
            )
            return

        idx = selected[0]
        app = self.apps[idx]
        self._clear_error()

        def _fetch_token():
            try:
                if requests is None:
                    raise RuntimeError("Le module 'requests' n'est pas installe.")

                cfg = self.token_config
                data = {
                    "client_id": app["client_id"],
                    "client_secret": app["client_secret"],
                    "scope": cfg.get("scope", "IdentityServerApi"),
                    "grant_type": cfg.get("grant_type", "password"),
                    "username": cfg.get("username", "admin"),
                    "password": cfg.get("password", "P@$$w0rd1234"),
                }
                headers = {"Content-Type": "application/x-www-form-urlencoded"}

                response = requests.post(
                    cfg.get("token_url", "http://localhost:9190/connect/token"),
                    headers=headers,
                    data=data,
                    timeout=10,
                )
                response.raise_for_status()
                token_data = response.json()

                access_token = token_data.get("access_token", "")
                expires_in = token_data.get("expires_in", 3600)
                expiry_time = datetime.now() + timedelta(seconds=expires_in)
                expiry_str = expiry_time.strftime("%d/%m/%Y %H:%M:%S")

                bearer = f"Bearer {access_token}"

                def _update_ui():
                    self.bearer_var.set(bearer)
                    self.expiry_var.set(expiry_str)
                    messagebox.showinfo(
                        "Succes",
                        f"Token genere pour {app['name']} !\nExpire le {expiry_str}",
                        parent=self,
                    )

                self.after(0, _update_ui)

            except Exception as e:
                self.after(0, lambda: self._show_error(str(e)))

        threading.Thread(target=_fetch_token, daemon=True).start()

    # ── CRUD : Ajouter ───────────────────────────────────────────────────────
    def _open_add_dialog(self):
        dialog = tk.Toplevel(self)
        dialog.title("Ajouter une application")
        dialog.geometry("550x180")
        dialog.resizable(False, False)
        dialog.grab_set()

        tk.Label(dialog, text="Nom", anchor="w", width=15).grid(row=0, column=0, padx=10, pady=8)
        name_entry = tk.Entry(dialog, width=40)
        name_entry.grid(row=0, column=1, padx=10, pady=8)

        tk.Label(dialog, text="Client ID", anchor="w", width=15).grid(row=1, column=0, padx=10, pady=8)
        id_entry = tk.Entry(dialog, width=40)
        id_entry.grid(row=1, column=1, padx=10, pady=8)

        tk.Label(dialog, text="Client Secret", anchor="w", width=15).grid(row=2, column=0, padx=10, pady=8)
        secret_entry = tk.Entry(dialog, width=40)
        secret_entry.grid(row=2, column=1, padx=10, pady=8)

        def confirm():
            name = name_entry.get().strip()
            client_id = id_entry.get().strip()
            client_secret = secret_entry.get().strip()

            if not name or not client_id or not client_secret:
                messagebox.showwarning("Attention", "Tous les champs sont obligatoires !", parent=dialog)
                return

            new_app = {"name": name, "client_id": client_id, "client_secret": client_secret}
            self.apps.append(new_app)
            self.save_callback()
            self._rebuild_table()
            dialog.destroy()

        tk.Button(dialog, text="Confirmer", command=confirm, bg="green", fg="white", width=15).grid(
            row=3, column=0, padx=10, pady=10
        )
        tk.Button(dialog, text="Annuler", command=dialog.destroy, width=15).grid(
            row=3, column=1, padx=10, pady=10
        )

    # ── CRUD : Modifier ──────────────────────────────────────────────────────
    def _open_edit_dialog(self):
        selected = [i for i, v in enumerate(self.check_vars) if v.get()]
        if len(selected) != 1:
            messagebox.showwarning(
                "Attention",
                "Veuillez selectionner exactement une application a modifier.",
                parent=self,
            )
            return
        idx = selected[0]
        app = self.apps[idx]

        dialog = tk.Toplevel(self)
        dialog.title("Modifier une application")
        dialog.geometry("550x180")
        dialog.resizable(False, False)
        dialog.grab_set()

        tk.Label(dialog, text="Nom", anchor="w", width=15).grid(row=0, column=0, padx=10, pady=8)
        name_entry = tk.Entry(dialog, width=40)
        name_entry.insert(0, app.get("name", ""))
        name_entry.grid(row=0, column=1, padx=10, pady=8)

        tk.Label(dialog, text="Client ID", anchor="w", width=15).grid(row=1, column=0, padx=10, pady=8)
        id_entry = tk.Entry(dialog, width=40)
        id_entry.insert(0, app.get("client_id", ""))
        id_entry.grid(row=1, column=1, padx=10, pady=8)

        tk.Label(dialog, text="Client Secret", anchor="w", width=15).grid(row=2, column=0, padx=10, pady=8)
        secret_entry = tk.Entry(dialog, width=40)
        secret_entry.insert(0, app.get("client_secret", ""))
        secret_entry.grid(row=2, column=1, padx=10, pady=8)

        def confirm():
            name = name_entry.get().strip()
            client_id = id_entry.get().strip()
            client_secret = secret_entry.get().strip()

            if not name or not client_id or not client_secret:
                messagebox.showwarning("Attention", "Tous les champs sont obligatoires !", parent=dialog)
                return

            self.apps[idx] = {"name": name, "client_id": client_id, "client_secret": client_secret}
            self.save_callback()
            self._rebuild_table()
            dialog.destroy()

        tk.Button(dialog, text="Sauvegarder", command=confirm, bg="green", fg="white", width=15).grid(
            row=3, column=0, padx=10, pady=10
        )
        tk.Button(dialog, text="Annuler", command=dialog.destroy, width=15).grid(
            row=3, column=1, padx=10, pady=10
        )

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
