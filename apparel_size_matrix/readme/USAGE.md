On the sales order, purchase order, customer invoice and vendor bill forms, the
lines are shown as a size matrix. The *Matrix* and *Variant Detail* buttons
switch between the matrix and the standard list of lines; the browser remembers
the choice.

In the matrix:

1. *Add a style* picks a base product and adds its block, with the sizes of its
   scale as columns.
2. The scale button changes the scale; *from* and *to* narrow the range; the
   list button picks the sizes one by one, with *Select All* and *Deselect All*.
   A size that has a quantity stays shown.
3. *+ Add a color* adds a row: pick a color or type a new one. The new row
   takes the compositions of the row above it; change them with the tags of
   the row (several compositions per row).
4. Type the quantity of each size. The size and the color are added to the
   product if needed and the variant is created, or reused if it exists; the
   line is created, updated or removed (quantity 0) when the cell is left.
   Save the order as usual.
5. The unit price of a row applies to all its sizes. The bin icons remove a
   row or a whole style.
6. The photo, the HS code and the customer code typed on a style are written
   on the product: they show on every document of that style (the customer
   code on those of that customer).

Products not entered through the matrix are listed under *Other products* and
edited in *Variant Detail*, with the sections and notes. *Total units* counts
the styles only. The *Tax Excl.* / *Tax Incl.* switch of the order applies to
the matrix. Once an order is confirmed, its delivery or receipt keeps the
standard list: one line per size and color, its description listing the
compositions.

On a purchase order, set the *Customer* the goods are bought for: the matrix
shows that customer's codes. A row takes the vendor price of its variants until
a price is typed for it; a typed price is kept when quantities change. Once the
order is confirmed, its receipt lists one line per size and color.

Confirming a purchase order that has a *Customer* creates the quotation of that
customer, in draft: the same styles, sizes, rows and quantities, each line
linked to the purchase line it sells. The prices are those of the customer's
pricelist, not the purchase prices. Sections, notes, products that cannot be
sold and rows without quantities are left out. The quotation names the purchase
order as its source document; its *Purchase* smart button opens the purchase
order, whose *Sale* button (shown to sales users) opens the quotation.
Cancelling the purchase order leaves a warning activity on the quotation;
confirming it again does not create a second one. Changes made to the purchase
order once confirmed are not carried to the quotation.

Invoices and bills created from orders keep the compositions of the order
lines and show the sizes picked on the orders. On a bill, the customer codes are
those of the customer of its purchase orders. Invoices and bills can also be
typed in the matrix directly: prices and taxes come from the product as on any
invoice line, and the unit price of a row applies to all its sizes.

The PDF reports print the styles as a matrix: product (with its style code and
description), customer code, composition, color, a column per size and the
quantity, then the unit price, taxes and amount. That is the case for the
quotation, sales order and pro-forma invoice, the purchase order, and the
customer invoice and vendor bill; the request for quotation prints the
quantities only, as usual. The image and HS code columns are only printed when
a style of the document has one, the taxes (by their label on invoices, as in
the standard table) when a row has some. The other lines
stay in the standard table, which is left out when it has nothing to print.
Invoices and bills are printed compact: less room between the sections and
around the rows. Localized invoice reports built on the standard one, such as
the Argentinian one, keep their own elements. With the Argentinian
localization, the module Apparel Size Matrix - Argentina
(`apparel_size_matrix_l10n_ar`, installed automatically) prints the prices of
the matrix as that report does: VAT included on B and C documents.

Demo data:

* Three base products: Classic Shorts (letter sizes, image and HS code),
  Tailored Trousers (waist sizes, image and HS code) and Knit Scarf (one size,
  neither). They have customer codes for "Acme Corporation" and "Azure
  Interior", and a vendor price at "Wood Corner".
* Sales: a quotation for "Acme Corporation" with the three scales, a row with
  two compositions, a color added without quantities and a labeling service
  under *Other products*; a confirmed order for "Azure Interior", delivered in
  one line per size and color and invoiced (draft); a quotation for "The
  Jackson Group" whose report has no image nor HS code column.
* Purchase: a request for quotation bought for "Acme Corporation" (its codes,
  and a row priced by hand), and a confirmed purchase order bought for "Azure
  Interior", whose receipt holds one line per size and color, which is billed
  (draft) and which created a quotation for "Azure Interior".
* Invoicing: a draft invoice for "The Jackson Group" typed in the matrix,
  without an order.
