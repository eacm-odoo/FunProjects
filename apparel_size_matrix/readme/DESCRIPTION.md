Size matrix for apparel orders.

Apparel orders are read per style: one row per color and composition, one
column per size, and the quantity, unit price and amount of each row. This
module lets salespeople, buyers and accountants type their documents that
way, in a matrix on the sales order, purchase order, customer invoice and vendor
bill forms, and prints them the same way: quotations, sales orders, pro-forma
invoices, requests for quotation, purchase orders, invoices and bills.

Size, color and composition are native product attributes. Sizes and colors
are variants created when a quantity is typed (dynamic variants), so stock,
deliveries and invoices are kept per size and color; base products need no
pre-generated combinations. Composition is a multi-select attribute picked on
each row and carried by its lines. Sizes are grouped in scales (letters XS to
XXL, waist 26 to 52, one size), and each style picks its range.

The image, HS code and customer code of a style are typed in the matrix too.
A purchase order names the customer the goods are bought for, and shows that
customer's codes, as do its bills. Invoices and bills keep the compositions of
the order lines and the sizes picked on the orders.

Confirming a purchase order bought for a customer creates the quotation of that
customer in draft, with the same styles, sizes, rows and quantities, each line
linked to the purchase line it sells.

With the Argentinian localization, the bridge module Apparel Size Matrix -
Argentina (`apparel_size_matrix_l10n_ar`) is installed too: invoices print the
prices of the matrix as the Argentinian report prints its lines.
