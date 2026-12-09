# The registry adds the models in import order: the documents inherit from the
# mixin, which must come first.
from . import size_matrix_mixin

# isort: split
from . import (
    account_move,
    account_move_line,
    product_attribute,
    product_customer_code,
    product_product,
    product_size_scale,
    product_template,
    purchase_order,
    purchase_order_line,
    sale_order,
    sale_order_line,
)
