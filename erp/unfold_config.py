from django.urls import reverse_lazy
from django.utils.translation import gettext_lazy as _

UNFOLD = {
    # --- Site chrome ---
    "SITE_TITLE": "ERP Admin",
    "SITE_HEADER": "MEDHA TELECOM",
    "SITE_URL": reverse_lazy("erp_admin_dashboard"),
    "SITE_SYMBOL": "warehouse",

    # --- Sidebar / Menu ---
    "SIDEBAR": {
        "show_search": True,
        # True রাখলে ডানপাশে Django যেসব app অটো-শো করে সেগুলোও থাকবে।
        # ডুপ্লিকেট এড়াতে চাইলে False করে দাও।
        "show_all_applications": False,
        "navigation": [

            # ---------------- Navigation ----------------
            {
                "title": _("Navigation"),
                "items": [
                    {
                        "title": _("Dashboard"),
                        "icon": "dashboard",
                        "link": reverse_lazy("erp_admin_dashboard"),
                    },

                    {
                        "title": "Reports",
                        "icon": "bar_chart",
                        "link": reverse_lazy("erp_admin_reports")

                    },
                ],
            },

            # ---------------- Catalog / Products ----------------
            {
                "title": _("Catalog"),
                "separator": True,
                "items": [
                    {
                        "title": _("Product Groups"),
                        "icon": "category",
                        "link": reverse_lazy("admin:products_productgroup_changelist"),
                    },
                    {
                        "title": _("Brands"),
                        "icon": "branding_watermark",
                        "link": reverse_lazy("admin:products_brand_changelist"),
                    },
                    {
                        "title": _("Units"),
                        "icon": "straighten",
                        "link": reverse_lazy("admin:products_unit_changelist"),
                    },
                    {
                        "title": _("Products"),
                        "icon": "inventory_2",
                        "link": reverse_lazy("admin:products_product_changelist"),
                    },
                    {
                        "title": _("Price History"),
                        "icon": "price_change",
                        "link": reverse_lazy("admin:products_productpricehistory_changelist"),
                    },
                ],
            },

            # ---------------- Purchase ----------------
            {
                "title": _("Purchase"),
                "separator": True,
                "items": [
                    {
                        "title": _("Purchase Vouchers"),
                        "icon": "shopping_cart",
                        "link": reverse_lazy("admin:purchase_purchasevoucher_changelist"),
                    },
                    {
                        "title": _("Purchase Lines"),
                        "icon": "view_list",
                        "link": reverse_lazy("admin:purchase_purchaseline_changelist"),
                    },
                    {
                        "title": _("Purchase Returns"),
                        "icon": "assignment_return",
                        "link": reverse_lazy("admin:purchase_purchasereturnvoucher_changelist"),
                    },
                    {
                        "title": _("Purchase Return Lines"),
                        "icon": "format_list_bulleted",
                        "link": reverse_lazy("admin:purchase_purchasereturnline_changelist"),
                    },
                ],
            },

            # ---------------- Sales ----------------
            {
                "title": _("Sales"),
                "separator": True,
                "items": [
                    {
                        "title": _("Sale Vouchers"),
                        "icon": "sell",
                        "link": reverse_lazy("admin:sales_salevoucher_changelist"),
                    },
                    {
                        "title": _("Sale Lines"),
                        "icon": "list_alt",
                        "link": reverse_lazy("admin:sales_saleline_changelist"),
                    },
                    {
                        "title": _("Sale Returns"),
                        "icon": "assignment_returned",
                        "link": reverse_lazy("admin:sales_salereturnvoucher_changelist"),
                    },
                    {
                        "title": _("Sale Return Lines"),
                        "icon": "replay",
                        "link": reverse_lazy("admin:sales_salereturnline_changelist"),
                    },
                ],
            },

            # ---------------- Accounting ----------------
            {
                "title": _("Accounting"),
                "separator": True,
                "items": [
                    {
                        "title": _("Ledger Groups"),
                        "icon": "account_tree",
                        "link": reverse_lazy("admin:accounting_accountgroup_changelist"),
                    },
                    {
                        "title": _("Ledgers"),
                        "icon": "account_balance_wallet",
                        "link": reverse_lazy("admin:accounting_account_changelist"),
                    },
                    {
                        "title": _("Journals"),
                        "icon": "menu_book",
                        "link": reverse_lazy("admin:accounting_journal_changelist"),
                    },
                    {
                        "title": _("Journal Entries"),
                        "icon": "receipt_long",
                        "link": reverse_lazy("admin:accounting_journalentry_changelist"),
                    },
                    {
                        "title": _("Journal Lines"),
                        "icon": "subtitles",
                        "link": reverse_lazy("admin:accounting_journalline_changelist"),
                    },
                ],
            },

            # ---------------- RMA (optional) ----------------
            # RMA অ্যাপ/অ্যাডমিন না থাকলে নিচের ব্লকটা কমেন্ট করে দিও।
            {
                "title": _("RMA"),
                "separator": True,
                "items": [
                    {
                        "title": _("RMA Requests"),
                        "icon": "assignment",
                        "link": reverse_lazy("admin:rma_rmarequest_changelist"),
                    },
                    {
                        "title": _("RMA Lines"),
                        "icon": "format_list_numbered",
                        "link": reverse_lazy("admin:rma_rmarequestline_changelist"),
                    },
                ],
            },

            # ---------------- Users & Roles ----------------
            {
                "title": _("Users"),
                "separator": True,
                "items": [
                    {
                        "title": _("User"),
                        "icon": "groups",
                        "link": reverse_lazy("admin:auth_user_changelist"),
                    },
                    {
                        "title": _("User Roles"),
                        "icon": "admin_panel_settings",
                        "link": reverse_lazy("admin:users_role_changelist"),
                    },
                    # যদি UserRole (mapping) আলাদা দেখতে চাও:
                    # {
                    #     "title": _("User ↔ Role Mapping"),
                    #     "icon": "badge",
                    #     "link": reverse_lazy("admin:users_userrole_changelist"),
                    # },
                ],
            },
        ],
    },
}
