* Variants are created when a quantity is typed: a quotation cancelled or a row
  removed can leave variants that no document uses. Archive them from the
  product if needed.
* Changes made to a purchase order once confirmed are not carried to the
  quotation created from it.
* The matrix has no discount column: a discount typed on lines in *Variant
  Detail* shows in the amounts, while the unit price of the row stays the price
  before discount.
* Size curves (spreading a total over the sizes, such as 2-3-3-2) are not
  handled: quantities are typed size by size.
* Receipts, deliveries and stock reports keep the standard list of lines, as
  agreed.
