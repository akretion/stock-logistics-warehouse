# Copyright 2026 Akretion - Raphaël Reverdy
# Copyright 2020 Tecnativa - Carlos Roca
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).

from odoo.tests.common import TransactionCase


class StockInventoryIncludeExhaustedTest(TransactionCase):
    def setUp(self):
        super().setUp()

        self.inventory_model = self.env["stock.inventory"]
        self.location_model = self.env["stock.location"]
        self.res_users_model = self.env["res.users"]

        self.company = self.env.ref("base.main_company")
        self.partner = self.ref("base.res_partner_4")

        self.user = self.res_users_model.create(
            {
                "name": "Test Account User",
                "login": "user_1",
                "email": "example@yourcompany.com",
                "company_id": self.company.id,
                "company_ids": [(4, self.company.id)],
            }
        )

        self.product1 = self.env["product.product"].create(
            {
                "name": "Product for parent location",
                "type": "consu",
                "is_storable": True,
                "default_code": "PROD1",
            }
        )
        self.product2 = self.env["product.product"].create(
            {
                "name": "Product for child location",
                "type": "consu",
                "is_storable": True,
                "default_code": "PROD2",
            }
        )

        self.location = self.location_model.create(
            {"name": "Inventory tests 1", "usage": "internal"}
        )

        self.env["stock.quant"].create(
            {
                "product_id": self.product1.id,
                "location_id": self.location.id,
                "quantity": 4,
            }
        )

    def _create_inventory_all_products(self, name, location, include_exhausted):
        inventory = self.inventory_model.create(
            {
                "name": name,
                "location_ids": [(4, location.id)],
                "include_exhausted": include_exhausted,
                "responsible_id": self.env.user.id,
            }
        )
        return inventory

    def test_not_including_exhausted(self):
        """Check if products with no stock are not included into the inventory
        if the including exhausted option is disabled."""
        inventory_not_inc = self._create_inventory_all_products(
            "not_included", self.location, False
        )
        inventory_not_inc.action_state_to_in_progress()
        lines = inventory_not_inc.stock_quant_ids.product_id
        self.assertEqual(len(lines), 1, "Not all expected products are included")

    def test_including_exhausted(self):
        """Check if products with no stock are included into the inventory
        if the including exhausted option is enabled."""

        inventory_inc = self._create_inventory_all_products(
            # The products with no stock don't have a location,
            # that's why search the non-stocked in all locations
            "included",
            self.location,
            True,
        )

        inventory_inc.action_state_to_in_progress()
        lines = inventory_inc.stock_quant_ids.product_id
        self.assertEqual(
            len(lines),
            self.env["product.product"].search_count(
                [("type", "=", "consu"), ("is_storable", "=", True)]
            ),
            "The products with no stock are not included",
        )
