// Keep the terminal/stderr attached in debug builds; production
// Windows bundles hide the console so the app looks native.
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

fn main() {
    kairos_lib::run()
}
