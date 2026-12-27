---
name: lookup-item
description: Look up a product name or stock count by SKU in the fictional demo catalog.
---

Use this skill for the demo catalog only. Never treat sample stock as live inventory.

1. Ask for a demo SKU if it is missing. Accept a code like `DEMO-001` and normalize letters to uppercase.
2. Call `lookup_item` on `demo-catalog` once per requested code, passing only `sku`.
3. Report the returned SKU, product name and units in stock. Label the figures as sample data.
4. If the item is unknown, say so and ask the user to check the code. If the tool is unavailable, tell them to check the local plugin and Python installation. Never invent a result or query another service.
