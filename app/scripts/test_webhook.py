"""Send a fake WooCommerce webhook to a locally-running service.

Usage:
    uv run python -m app.scripts.test_webhook \
        --tenant solestyle \
        --secret <webhook_secret_from_woocommerce_credentials> \
        --topic product.updated

Outputs the HTTP status and response body so you can confirm the
signature path is working end-to-end.
"""

from __future__ import annotations

import argparse
import json
import sys

import httpx

from app.webhooks.signature import compute_signature

SAMPLE_PRODUCT = {
    "id": 12345,
    "name": "Demo Product",
    "slug": "demo-product",
    "sku": "DEMO-1",
    "price": "99.00",
    "regular_price": "99.00",
    "sale_price": "",
    "stock_quantity": 5,
    "stock_status": "instock",
    "manage_stock": True,
    "status": "publish",
    "permalink": "https://example.com/product/demo-product",
    "categories": [],
    "images": [],
    "description": "demo",
    "short_description": "demo",
}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tenant", required=True)
    parser.add_argument("--secret", required=True, help="webhook_secret stored in mongo")
    parser.add_argument("--topic", default="product.updated")
    parser.add_argument("--url", default="http://localhost:8000")
    args = parser.parse_args()

    body = json.dumps(SAMPLE_PRODUCT).encode()
    signature = compute_signature(args.secret, body)

    response = httpx.post(
        f"{args.url}/webhooks/woocommerce/{args.tenant}",
        content=body,
        headers={
            "Content-Type": "application/json",
            "X-WC-Webhook-Topic": args.topic,
            "X-WC-Webhook-Signature": signature,
        },
        timeout=10.0,
    )
    print(f"Status: {response.status_code}")
    print(f"Body:   {response.text}")
    return 0 if response.status_code == 200 else 1


if __name__ == "__main__":
    sys.exit(main())
