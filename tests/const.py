"""Shared test-only constants (not part of the library API)."""

# Modify*.mask bit N = protobuf field N. group_id is always included for group writes.
MODIFY_GROUP_REMOTE_MASK = 0x102  # group_id + remote
MODIFY_GROUP_LED_MASK = 0x42  # group_id + led_mode
MODIFY_GROUP_BUZZER_MASK = 0x82  # group_id + buzzer_mode
MODIFY_GROUP_LED_BUZZER_MASK = 0xC2  # group_id + led_mode + buzzer_mode
MODIFY_GROUP_ID_ONLY_MASK = 0x2  # group_id alone (empty builder)
MODIFY_DEVICE_REVERSE_FLOW_MASK = 0x2
