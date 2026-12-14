# Copyright 2026 Akretion - Raphaël Reverdy
# Copyright 2020 Tecnativa - Carlos Roca
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).

from odoo import fields, models
from odoo.exceptions import UserError


class StockInventory(models.Model):
    _inherit = "stock.inventory"

    include_exhausted = fields.Boolean(
        name="Include Exhausted",
        help="Products selected will be added to all" " inventory locations",
    )

    def action_state_to_in_progress(self):
        # after super to let it throw ValidationError()
        super().action_state_to_in_progress()

        if not self.include_exhausted:
            return

        if not self.responsible_id:
            # responsible_id will be user_id on the quant
            # without it, quant will destroyed in
            # _unlink_zero_quants()
            raise UserError(
                self.env._(
                    "In order to include exhausted products, "
                    "you should set a responsible"
                )
            )

        if self.product_selection == "all":
            # force product_ids to all quants from the wh
            locations = self.location_ids.warehouse_id.view_location_id

            prod_groups = self.env["stock.quant"]._read_group(
                [
                    ("company_id", "in", [self.company_id.id, False]),
                    ("location_id", "child_of", locations.ids),
                ],
                groupby=["product_id"],
            )

            product_ids = self.env["product.product"].union(
                *(product_id[0] for product_id in prod_groups if product_id[0])
            )
            # we get a lot of products, we may need to filter it
            # when a product is in a bom kit
            # we do not count it in our exhausted feature
            # if you need it, implement it properly
            bom_kit = self.env["mrp.bom"].search(
                [
                    ("type", "=", "phantom"),
                    "|",
                    ("product_id", "in", product_ids),
                    ("product_tmpl_id", "in", product_ids.product_tmpl_id),
                ]
            )
            product_ids_in_kit = (
                bom_kit.product_id.product_tmpl_id | bom_kit.product_tmpl_id
            ).product_variant_ids.ids

            self.product_ids = [
                product_id
                for product_id in product_ids
                if product_id not in product_ids_in_kit
            ]

        # add exhausted products
        products_per_loc = {}
        # iterate all expected location
        for location in self.location_ids:
            products_per_loc[location.id] = []

        # fill with existing quants
        for quant in self.stock_quant_ids:
            # products_per_loc is expected location
            # like WH/Stock
            # if there is stock in a sublocation
            # we add this location as well
            # we don't add locations without stock
            # if not forced in self.location_id
            products_per_loc.setdefault(quant.location_id.id, []).append(
                quant.product_id.id
            )

        quants_to_create = []
        for location_id, product_ids in products_per_loc.items():
            for product_id in self.product_ids.ids:
                if product_id not in product_ids:
                    quants_to_create.append(
                        {
                            "to_do": True,
                            "user_id": self.responsible_id.id,
                            "inventory_date": self.date,
                            "current_inventory_id": self.id,
                            "product_id": product_id,
                            "location_id": location_id,
                        }
                    )
        if quants_to_create:
            self.env["stock.quant"].create(quants_to_create)
            # refresh stock_quant_ids with new quants
            self.stock_quant_ids = self._get_quants(self.location_ids)
