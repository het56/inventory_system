import pandas as pd

# Define the exact columns from your image
columns = [
    "Date", "Particulars", "Supplier", "Consignee", "Voucher Type", 
    "Voucher No.", "Supplier Invoice No.", "Supplier Invoice Date", 
    "Order No & Date", "Terms of Payment", "Other References", 
    "Terms of Delivery", "Receipt Note No & Date", "Receipt Doc./LR No.", 
    "Despatch Through", "Destination", "Quantity"
]

# Recreate the exact rows from your Tally image!
# 'None' creates the blank cells just like in your grouped Tally export
data = [
    ["20-Aug-26", "RR KABEL LIMITED", "RR KABEL LIMITED", "GEF COMPONENTS LLP", "TAX INVOICE PURCHASE", "DWAG-27009758", "DWAG-27009758", "20-Aug-26", None, "60 Days", None, None, None, None, None, None, None],
    [None, "COPPER WIRE 2MM", None, None, None, None, None, None, None, None, None, None, None, None, None, None, 200.000],
    ["20-Aug-26", "MEW ELECTRICALS LTD", "MEW ELECTRICALS LTD", "GEF COMPONENTS LLP", "TAX INVOICE PURCHASE", "MEW-E-2627-4891", "MEW-E-2627-4891", "20-Aug-26", None, "60 Days", None, None, None, None, None, None, None],
    [None, "COPPER FLATS 150X10 MM R1 FH", None, None, None, None, None, None, None, None, None, None, None, None, None, None, 389.640],
    [None, "COPPER FLATS 150X10 MM R1", None, None, None, None, None, None, None, None, None, None, None, None, None, None, 293.700],
    ["20-Aug-26", "MEW ELECTRICALS LTD", "MEW ELECTRICALS LTD", "GEF COMPONENTS LLP", "TAX INVOICE PURCHASE", "MEW-E-2627-4892", "MEW-E-2627-4892", "20-Aug-26", None, "60 Days", None, None, None, None, None, None, None],
    [None, "COPPER FLATS 150X10 MM R1", None, None, None, None, None, None, None, None, None, None, None, None, None, None, 95.940]
]

# Create the Excel file
df = pd.DataFrame(data, columns=columns)
df.to_excel("Tally_Test_Export.xlsx", index=False)
print("✅ Success! 'Tally_Test_Export.xlsx' has been created in your folder.")