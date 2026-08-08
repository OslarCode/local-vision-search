mod commands;
mod engine_client;
mod engine_runtime;

use commands::{
    cancel_indexing_job, delete_folder, engine_health, engine_port, get_indexing_job,
    image_preview, list_folders, query_image_preview, search_images, start_indexing,
};

use engine_runtime::EngineRuntime;

use tauri::{Manager, RunEvent};

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    let app = tauri::Builder::default()
        .plugin(tauri_plugin_shell::init())
        .plugin(tauri_plugin_dialog::init())
        .setup(|app| {
            let runtime = EngineRuntime::start(app)?;

            app.manage(runtime);

            Ok(())
        })
        .invoke_handler(tauri::generate_handler![
            engine_health,
            engine_port,
            list_folders,
            start_indexing,
            get_indexing_job,
            cancel_indexing_job,
            search_images,
            delete_folder,
            image_preview,
            query_image_preview,
        ])
        .build(tauri::generate_context!())
        .expect("No se pudo construir Local Vision Search");

    app.run(|app_handle, event| match event {
        RunEvent::ExitRequested { .. } | RunEvent::Exit => {
            let runtime = app_handle.state::<EngineRuntime>();

            tauri::async_runtime::block_on(runtime.shutdown());
        }

        _ => {}
    });
}
