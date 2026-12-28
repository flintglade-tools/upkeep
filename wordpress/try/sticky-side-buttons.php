<?php
require '/wordpress/wp-load.php';
echo 'settings after activation: ' . wp_json_encode(get_option('ssb_settings')) . "\n";
$b = fn($t, $i, $l, $c) => ['btn_text' => $t, 'btn_icon' => $i, 'btn_link' => $l, 'btn_color' => $c, 'btn_font_color' => '#ffffff'];
update_option('ssb_buttons', ['btns' => [
    $b('Call us', 'fas fa-phone', 'tel:123', '#1f5f8b'), $b('Email', 'far fa-envelope', 'mailto:a@example.com', '#7a3e9d'), $b('Mastodon', 'fab fa-mastodon', '/', '#2b6e4f'),
], 'btns_order' => 'sort=0&sort=1&sort=2']);
update_option('ssb_settings', ['btn_pos' => 'right', 'btn_hover' => 'dark', 'btn_anim' => 'slide', 'btn_z_index' => 5, 'show_on_pages' => 1, 'show_on_frontpage' => 1]);
