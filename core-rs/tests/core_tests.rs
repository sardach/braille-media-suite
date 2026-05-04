use braille_media_core::{gray_to_braille, RenderSettings};

#[test]
fn maps_single_dark_block_to_full_cell() {
    // 2x4 pixels all dark => all dots active => U+28FF
    let gray = vec![0u8; 8];
    let settings = RenderSettings {
        cols: 1,
        threshold: 150,
        invert: false,
    };

    let txt = gray_to_braille(&gray, 2, 4, &settings).expect("render");
    assert_eq!(txt, "⣿");
}

#[test]
fn inverts_logic() {
    // all light pixels with invert => active dots
    let gray = vec![255u8; 8];
    let settings = RenderSettings {
        cols: 1,
        threshold: 150,
        invert: true,
    };

    let txt = gray_to_braille(&gray, 2, 4, &settings).expect("render");
    assert_eq!(txt, "⣿");
}
