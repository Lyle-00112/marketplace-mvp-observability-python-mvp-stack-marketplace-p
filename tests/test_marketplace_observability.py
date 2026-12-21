import pytest

from src.marketplace_observability import BuyerUpdate, SellerAsset, handoff


def test_matching_asset_and_buyer_update_become_a_fulfillment_handoff():
    result = handoff(
        SellerAsset("seller-17", "order-204", "handmade lamp"),
        BuyerUpdate("buyer-8", "order-204", "payment confirmed"),
    )
    assert result.state == "ready_for_fulfillment"
    assert result.seller_id == "seller-17"


def test_an_update_for_another_order_is_rejected():
    with pytest.raises(ValueError, match="must name"):
        handoff(
            SellerAsset("seller-17", "order-204", "handmade lamp"),
            BuyerUpdate("buyer-8", "order-205", "payment confirmed"),
        )
