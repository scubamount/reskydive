# Reference: tests

Generated inventory of test modules and test functions under
`scubadive/tests/`. Run them with `python3 -m pytest scubadive/tests -q`.
Total tests: **104**


## `scubadive/tests/test_cli_server.py` (9 tests)

- `test_cli_platforms`
- `test_cli_models`
- `test_cli_parse`
- `test_cli_parse_literal_newlines`
- `test_cli_parse_error`
- `test_cli_exec_memory`
- `test_cli_prompt`
- `test_cli_run_echo`
- `test_server_endpoints`

## `scubadive/tests/test_codec_drawings_protocol.py` (11 tests)

- `test_pcm_duration_and_48k_check`
- `test_annex_b_parsing`
- `test_hevc_nal_types`
- `test_frame_tokens`
- `test_opus_roundtrip`
- `test_drawings_store_basic`
- `test_drawings_update_by_id_and_label`
- `test_canvases_limit`
- `test_ink_selection_copy_paste`
- `test_ink_errors`
- `test_protocol_helpers_and_decoder`

## `scubadive/tests/test_commands.py` (17 tests)

- `test_move_absolute_and_relative`
- `test_move_invalid_speed`
- `test_click_variants`
- `test_scroll`
- `test_drag`
- `test_press_hold_release`
- `test_text_preserves_raw`
- `test_sleep_wait_confirm`
- `test_sleep_is_not_sleep_seconds`
- `test_screenshot_commands`
- `test_drawing_commands`
- `test_ink_commands`
- `test_task_hotkey_misc`
- `test_validate_picture`
- `test_parse_reply_stops_at_error`
- `test_parse_commands_max_bytes`
- `test_geometry_helpers`

## `scubadive/tests/test_executor.py` (22 tests)

- `test_move_and_relative_move`
- `test_move_out_of_picture`
- `test_click_dismisses_annotation`
- `test_hold_release_state`
- `test_mouse_button_hold_errors`
- `test_press_rejects_held_modifier`
- `test_text_requires_release`
- `test_symbolic_hotkey`
- `test_confirm_requires_local`
- `test_reply_skips_rest_on_error`
- `test_drag`
- `test_scroll`
- `test_wait_and_sleep`
- `test_screenshots`
- `test_clear_annotations`
- `test_drawing_and_ink`
- `test_drawing_id_conflict_across_canvas`
- `test_hangup_sets_stopped`
- `test_negative_relative_move`
- `test_bare_sleep_is_noop`
- `test_cursor_speed_preset`
- `test_confirmation_flow`

## `scubadive/tests/test_models.py` (8 tests)

- `test_echo_model_reply_and_queue`
- `test_registry_providers`
- `test_command_model_pipes_json`
- `test_command_model_failure`
- `test_script_model_callable`
- `test_openai_compatible_roundtrip`
- `test_openai_compatible_image_message`
- `test_openai_compatible_http_error`

## `scubadive/tests/test_platforms.py` (7 tests)

- `test_get_platform_memory`
- `test_detect_platform_override`
- `test_get_platform_unknown`
- `test_macos_platform_dry_run`
- `test_linux_platform_dry_run`
- `test_wsl_platform_dry_run`
- `test_windows_platform_dry_run`

## `scubadive/tests/test_regressions.py` (13 tests)

- `test_windows_garbled_click_reply_is_retried_not_fatal`
- `test_bracketed_usage_syntax_is_retried`
- `test_first_request_carries_a_screenshot`
- `test_task_survives_a_long_run`
- `test_model_is_told_which_commands_failed`
- `test_windows_typing_is_one_call_with_exact_text`
- `test_kde_wayland_screenshot_is_not_empty`
- `test_missing_ydotoold_is_an_error_not_a_silent_success`
- `test_linux_alt_space_resolves`
- `test_text_with_apostrophe_is_typed`
- `test_windows_double_click_is_one_powershell_call`
- `test_unknown_key_does_not_leave_ctrl_held`
- `test_only_the_newest_screenshot_is_sent`

## `scubadive/tests/test_store_session.py` (13 tests)

- `test_task_store_lifecycle`
- `test_task_store_notes_memory`
- `test_task_store_history_and_snapshot`
- `test_protocol_event_roundtrip`
- `test_protocol_event_directions`
- `test_task_store_concurrent_creates`
- `test_protocol_errors`
- `test_session_send_executes_commands`
- `test_session_parse_error_skips`
- `test_session_model_error`
- `test_session_multi_step_and_hangup`
- `test_session_system_prompt_includes_notes`
- `test_config_from_dict_and_defaults`

## `scubadive/tests/test_wiki.py` (4 tests)

- `test_wiki_is_generated_and_current`
- `test_site_is_generated_and_current`
- `test_site_has_no_home_paths`
- `test_wiki_manifest_and_links`
