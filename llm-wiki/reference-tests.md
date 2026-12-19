# Reference: tests

Generated inventory of test modules and test functions under
`scubadive/tests/`. Run them with `python3 -m pytest scubadive/tests -q`.
Test functions: **199**. Parameterized cases and skips depend on the run.


## `scubadive/tests/test_cli_server.py` (9 functions)

- `test_cli_platforms`
- `test_cli_models`
- `test_cli_parse`
- `test_cli_parse_literal_newlines`
- `test_cli_parse_error`
- `test_cli_exec_memory`
- `test_cli_prompt`
- `test_cli_run_echo`
- `test_server_endpoints`

## `scubadive/tests/test_codec_drawings_protocol.py` (11 functions)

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

## `scubadive/tests/test_commands.py` (18 functions)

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
- `test_invalid_command_uses_normal_reply_error_path`
- `test_geometry_helpers`

## `scubadive/tests/test_executor.py` (22 functions)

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

## `scubadive/tests/test_input_safety.py` (16 functions)

- `test_stop_ends_batch_and_releases_every_hold`
- `test_failed_press_releases_temporary_and_preexisting_holds`
- `test_failed_release_remains_tracked_and_does_not_block_other_releases`
- `test_parse_rejection_releases_previous_hold_without_dispatching_prefix`
- `test_timed_press_waits_between_down_and_up_and_live_model_cannot_start_it`
- `test_invalid_button_state_cannot_move_the_pointer`
- `test_valid_button_release_moves_before_lifting`
- `test_live_click_cannot_inherit_executor_state`
- `test_unavailable_chord_never_sends_a_prefix`
- `test_duplicate_keys_are_rejected_before_any_dispatch`
- `test_result_sink_failure_stops_dispatch_and_releases_holds`
- `test_interrupted_release_attempts_remaining_inputs_before_propagating`
- `test_release_failure_preserves_original_error`
- `test_multiclick_reaches_the_adapter_as_one_gesture`
- `test_interrupted_click_releases_partial_button_down`
- `test_close_and_model_exception_release_previous_hold`

## `scubadive/tests/test_models.py` (9 functions)

- `test_echo_model_reply_and_queue`
- `test_registry_providers`
- `test_command_model_pipes_json`
- `test_command_model_failure`
- `test_command_timeout_does_not_disclose_arguments`
- `test_script_model_callable`
- `test_openai_compatible_roundtrip`
- `test_openai_compatible_image_message`
- `test_openai_compatible_http_error`

## `scubadive/tests/test_native_adapters.py` (25 functions)

- `test_explicit_dry_run_never_probes_or_dispatches`
- `test_linux_requires_session_helper_and_zero_exit`
- `test_x11_uses_only_x11_tools_and_both_scroll_axes`
- `test_wayland_never_uses_xwayland_or_guesses_an_unknown_key`
- `test_headless_linux_cannot_dispatch`
- `test_x11_capture_with_grim_installed_and_exact_crop`
- `test_x11_rejects_invalid_capture`
- `test_invalid_region_never_launches_capture`
- `test_hyprland_scales_points_and_offsets_crop`
- `test_hyprland_pointer_and_moves_use_same_picture_origin`
- `test_linux_image_clipboard_must_accept_the_png`
- `test_macos_requires_quartz`
- `test_macos_permission_denial_prevents_dispatch`
- `test_macos_right_drag_and_unicode_key_flags`
- `test_macos_retina_capture_uses_point_rect_and_validates_pixel_size`
- `test_macos_rejects_capture_and_clipboard_helper_failures`
- `test_macos_image_clipboard_is_typed_and_checked`
- `test_windows_propagates_missing_or_failed_bridge`
- `test_windows_literal_unicode_is_data_not_powershell_or_keycodes`
- `test_windows_scroll_and_cursor_use_signed_virtual_coordinates`
- `test_windows_screenshot_virtual_origin_and_region`
- `test_absent_region_cannot_expand_to_full_capture`
- `test_png_with_valid_checksums_but_invalid_pixel_data_is_rejected`
- `test_x11_scrot_uses_private_path_and_point_geometry`
- `test_x11_does_not_expose_literal_text_on_timeout`

## `scubadive/tests/test_observations.py` (19 functions)

- `test_text_only_never_captures_and_reports_result_even_across_requests`
- `test_model_sees_the_current_picture_size_after_resize`
- `test_visual_retry_gets_first_and_changed_image_failure_and_goal`
- `test_cli_visual_rehearsal_reports_both_steps_without_input`
- `test_visual_mode_refuses_an_empty_frame_before_first_request`
- `test_parser_feedback_on_retry_and_no_partial_dispatch`
- `test_command_model_receives_image_only_when_attached`
- `test_region_is_cropped_at_source_and_clipboard_never_faked`
- `test_invalid_capture_scope_rejects_entire_literal_reply`
- `test_indexed_png_requires_one_palette_before_pixel_data`
- `test_indexed_pixels_checked_before_model_call`
- `test_indexed_png_limits_partial_row_buffer`
- `test_non_memory_capture_requires_opt_in_even_if_model_requests_it`
- `test_live_model_needs_review_and_stable_target`
- `test_bad_supplied_image_cannot_bypass_initial_observation`
- `test_corrupt_pixels_never_reach_the_model`
- `test_review_rechecks_visual_target_before_dispatch`
- `test_live_approval_requires_an_explicit_yes_and_feedback_reports_effect`
- `test_disabled_vision_cannot_be_overridden_by_external_executor`

## `scubadive/tests/test_platforms.py` (7 functions)

- `test_get_platform_memory`
- `test_detect_platform_override`
- `test_get_platform_unknown`
- `test_macos_platform_dry_run`
- `test_linux_platform_dry_run`
- `test_wsl_platform_dry_run`
- `test_windows_platform_dry_run`

## `scubadive/tests/test_records.py` (14 functions)

- `test_two_click_record_agrees_across_cli_and_http`
- `test_only_allowlisted_metadata_reaches_disk_and_file_creation_is_exclusive`
- `test_invalid_only_reply_is_recorded_without_prompt`
- `test_replay_cannot_execute_commands_or_create_platforms`
- `test_review_distinguishes_dispatched_from_observed_and_declined`
- `test_zero_scroll_never_claims_delivery_or_calls_the_observer`
- `test_an_empty_release_never_claims_delivery_or_calls_the_observer`
- `test_rejected_proposal_has_a_safe_reason_and_matches_literal_record`
- `test_replay_rejects_impossible_evidence`
- `test_record_keeps_completed_and_interrupted_commands`
- `test_automatic_release_failure_reaches_the_record`
- `test_impossible_local_input_and_false_cleanup_are_rejected`
- `test_literal_dry_run_keeps_adapter_name_without_claiming_input`
- `test_native_dry_run_cannot_claim_observed_input`

## `scubadive/tests/test_rehearsal.py` (10 functions)

- `test_missing_config_cannot_fall_back_to_demo`
- `test_no_model_means_no_implicit_demo`
- `test_desktop_permissions_cannot_be_abbreviated`
- `test_run_and_interactive_report_failure`
- `test_exec_rejects_prefix_and_empty_batch`
- `test_native_selection_requires_explicit_input_permission`
- `test_exec_releases_on_success`
- `test_checked_in_config_is_offline_and_matches_the_literal_rehearsal`
- `test_platform_inventory_cannot_report_simulated_display_as_real`
- `test_echo_demo_id_cannot_silently_route_to_another_provider`

## `scubadive/tests/test_session_lifecycle.py` (12 functions)

- `test_drains_do_not_disconnect_event_delivery_and_sessions_do_not_share_queues`
- `test_api_rejects_malformed_input_and_reports_turn_failures`
- `test_serve_never_enables_live_input_from_config`
- `test_http_preserves_prior_receipts_if_provider_fails_mid_turn`
- `test_provider_details_never_reach_cli_or_http_events`
- `test_failed_request_leaves_no_unmatched_prompt_or_stale_holds`
- `test_close_cancels_remaining_actions`
- `test_close_during_gesture_only_allows_cleanup`
- `test_cancelled_chord_retains_both_interruption_and_failed_cleanup`
- `test_same_session_serializes_turns_different_sessions_do_not_block`
- `test_trusted_http_fixture_supplies_changed_observations_only_to_model`
- `test_task_commands_change_the_external_store_and_survive_reopen`

## `scubadive/tests/test_site_demo.py` (9 functions)

- `test_export_reaches_documents_only_after_save`
- `test_visual_assistance_never_clicks_or_changes_the_report`
- `test_cancel_checks_an_empty_folder_without_export`
- `test_setup_command_matches_replay`
- `test_share_card_uses_the_desktop_illustration`
- `test_replay_in_browser`
- `test_walkthrough_and_hyperframes_share_export_frames`
- `test_autoplay_cycles_all_scenarios_without_stealing_focus`
- `test_bench_data_has_no_platform_dependent_floats`

## `scubadive/tests/test_store_session.py` (13 functions)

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

## `scubadive/tests/test_wiki.py` (5 functions)

- `test_wiki_is_generated_and_current`
- `test_site_is_generated_and_current`
- `test_site_has_no_home_paths`
- `test_wiki_manifest_and_links`
- `test_symbol_rows_have_no_dangling_space_for_undocumented_classes`
