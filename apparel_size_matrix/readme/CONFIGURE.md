1. In *Sales > Configuration > Settings*, enable *Variants*.
2. The module installs three attributes, in *Sales > Products > Attributes*:
   *Apparel Size* and *Apparel Color* (variants created dynamically) and
   *Composition* (multi-checkbox, no variant). Their *Size Matrix Role* tells
   the matrix which is which; another attribute can take a role instead.
   Add or rename the values freely: colors can also be created from an order.
3. The size scales are in *Sales > Products > Size Scales*: letters XS to XXL,
   waist 26 to 52 (even sizes) and one size. A scale lists the sizes offered as
   columns; each style picks a range in the order.
4. On each base product, set the *Style Code* and the *Size Scale*. No
   attribute is needed: the orders add the sizes, colors and compositions they
   use. The *HS Code* (*Inventory* tab) is shared by all the variants of the
   style and given to the new ones.
5. The codes customers give to a style are in the *Sales* tab of the product,
   in *Sales > Products > Customer Codes*, or typed in the matrix.
6. A product with other attributes than size, color and composition cannot be
   entered in the matrix: use *Variant Detail* for it.
7. Sales, purchase and invoicing users need no product rights to work in the
   matrix: they can create colors and set the image, HS code and customer
   codes of a style from a document. Vendor prices are set as usual, in the
   *Purchase* tab of the product.
8. Products bought for a customer must not use the *Replenish on Order (MTO)*
   route with *Buy*: the quotation created from the purchase order would buy
   them a second time once confirmed. With the default routes, it is delivered
   from the goods received.
