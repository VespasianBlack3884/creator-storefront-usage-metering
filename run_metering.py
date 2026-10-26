from src.usage_metering import build_demo_meter


if __name__ == "__main__":
    print(build_demo_meter().invoice_line("shop_42"))
