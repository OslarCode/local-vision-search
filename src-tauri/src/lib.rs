mod commands;
mod engine_client;

use commands::{
    cancel_indexing_job, delete_folder, engine_health, get_indexing_job, image_preview,
    list_folders, query_image_preview, search_images, start_indexing,
};

use engine_client::EngineClient;

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    let _ = dotenvy::dotenv();

    let engine = EngineClient::from_environment()
        .expect("No se pudo configurar el cliente del engine local");

    tauri::Builder::default()
        .plugin(tauri_plugin_dialog::init())
        .manage(engine)
        .invoke_handler(tauri::generate_handler![
            engine_health,
            list_folders,
            start_indexing,
            get_indexing_job,
            cancel_indexing_job,
            search_images,
            delete_folder,
            image_preview,
            query_image_preview,
        ])
        .run(tauri::generate_context!())
        .expect("No se pudo iniciar Local Vision Search");
}
