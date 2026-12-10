// SPDX-License-Identifier: GPL-3.0-or-later
//! mecena-clipdb: estrae da ogni originale giroscopio, accelerometro, posa, readout, sensore e ottica nel database
//! `MecenaClipDB` (formato in `gyroflow_plugin_base::clipdb`). Usa lo stesso parser e le stesse calibrazioni di Stabilize.
//!
//!   mecena-clipdb scan <database> <cartella|file>... [--force]
//!   mecena-clipdb find <database> <file>
//!   mecena-clipdb link <database> <file esterno> <clip interna|id> [--offset N]
//!                                                 il RAW di un registratore usa i dati della clip interna
//!   mecena-clipdb timeline <mappa.json>          rende attiva una mappa di timeline per gli adjustment clip
//!   mecena-clipdb list

use gyroflow_plugin_base::clipdb::{ self, ClipDb };
use std::path::{ Path, PathBuf };

const VIDEO_EXT: &[&str] = &["mp4", "mov", "mxf", "m4v", "insv", "360", "braw", "r3d", "mkv", "avi", "crm"];

fn usage() -> ! {
    eprintln!("Uso:\n  mecena-clipdb scan <database> <cartella|file>... [--force]\n  mecena-clipdb find <database> <file>\n  mecena-clipdb link <database> <file esterno> <clip interna|id> [--offset N]\n  mecena-clipdb timeline <mappa.json>\n  mecena-clipdb list");
    std::process::exit(2)
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let code = match args.first().map(String::as_str) {
        Some("scan") if args.len() >= 3 => scan(Path::new(&args[1]), &args[2..]),
        Some("find") if args.len() == 3 => {
            let db = ClipDb::open(Path::new(&args[1])).unwrap_or_else(|| { eprintln!("Database non valido: {}", args[1]); std::process::exit(1) });
            match db.find_by_media(&args[2]) {
                Some(e) => { println!("{}\n{}", db.project_path(&e.id).display(), e.summary); 0 }
                None => { eprintln!("Nessuna clip per {}", args[2]); 1 }
            }
        }
        Some("link") if args.len() >= 4 => link(Path::new(&args[1]), &args[2], &args[3], &args[4..]),
        Some("timeline") if args.len() == 2 => {
            let path = std::fs::canonicalize(&args[1]).unwrap_or_else(|_| PathBuf::from(&args[1]));
            match clipdb::TimelineMap::open(&path) {
                Some(map) => {
                    let mut cfg = clipdb::read_config();
                    cfg.active_timeline = Some(path.clone());
                    clipdb::write_config(&cfg).expect("configurazione non scrivibile");
                    println!("Timeline attiva: «{}», {} segmenti, {} adjustment clip", map.timeline, map.segments.len(), map.adjustments.len());
                    0
                }
                None => { eprintln!("Mappa non valida: {}", path.display()); 1 }
            }
        }
        Some("list") => {
            let cfg = clipdb::read_config();
            for d in &cfg.databases { println!("{}", d.display()); }
            if let Some(t) = &cfg.active_timeline { println!("timeline attiva: {}", t.display()); }
            0
        }
        _ => usage(),
    };
    std::process::exit(code);
}

fn link(root: &Path, external: &str, internal: &str, rest: &[String]) -> i32 {
    let offset = match rest {
        [] => 0.0,
        [flag, v] if flag == "--offset" => match v.parse::<f64>() { Ok(v) => v, Err(_) => usage() },
        _ => usage(),
    };
    let Some(db) = ClipDb::open(root) else { eprintln!("Database non valido: {}", root.display()); return 1 };
    let Some(entry) = db.get(internal).or_else(|| db.find_by_media(internal)).cloned() else {
        eprintln!("La clip interna non è nel database: esegui prima `scan` sugli originali");
        return 1
    };
    let external = std::fs::canonicalize(external).map(|p| p.to_string_lossy().to_string()).unwrap_or_else(|_| external.to_string());
    let link = clipdb::Link { external: external.clone(), clip_id: entry.id.clone(), frame_offset: offset, method: "manuale".into(), note: String::new() };
    if let Err(e) = clipdb::update_index(root, |db| db.set_link(link)) { eprintln!("index.json: {e}"); return 1; }
    println!("{external} → {} (offset {offset:+} frame)", entry.file_name);
    0
}

fn collect(path: &Path, out: &mut Vec<PathBuf>) {
    if path.is_dir() {
        if path.file_name().is_some_and(|n| n == clipdb::DB_DIR_NAME || n.to_string_lossy().starts_with('.')) {
            return;
        }
        if let Ok(rd) = std::fs::read_dir(path) {
            let mut entries: Vec<_> = rd.flatten().map(|e| e.path()).collect();
            entries.sort();
            for p in entries { collect(&p, out); }
        }
    } else if path.extension().map(|e| e.to_string_lossy().to_lowercase()).is_some_and(|e| VIDEO_EXT.contains(&e.as_str()))
        && !path.file_name().is_some_and(|n| n.to_string_lossy().starts_with("._")) {
        out.push(path.to_path_buf());
    }
}

fn scan(root: &Path, inputs: &[String]) -> i32 {
    let force = inputs.iter().any(|a| a == "--force");
    let mut files = Vec::new();
    for i in inputs.iter().filter(|a| *a != "--force") {
        collect(Path::new(i), &mut files);
    }
    let (mut done, mut skipped, mut failed) = (0, 0, 0);
    for (n, file) in files.iter().enumerate() {
        let name = file.file_name().unwrap_or_default().to_string_lossy();
        // Each clip is saved as it goes: an interrupted scan keeps what it read
        match clipdb::scan_file(root, file, force) {
            Ok(clipdb::Scan::Extracted(entry)) => { println!("[{}/{}] {name}: {}", n + 1, files.len(), entry.summary); done += 1; }
            Ok(clipdb::Scan::Unchanged(_)) => skipped += 1,
            Err(e) => { failed += 1; eprintln!("[{}/{}] {name}: {e}", n + 1, files.len()); }
        }
    }
    let _ = clipdb::register_database(root);
    println!("{done} estratte, {skipped} già aggiornate, {failed} senza dati movimento o illeggibili · {}", root.display());
    if failed > 0 && done + skipped == 0 { 1 } else { 0 }
}
