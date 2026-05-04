use std::error::Error;
use std::fmt::{Display, Formatter};

#[derive(Debug)]
pub enum BrailleError {
    InvalidDimensions,
    InvalidWidth,
}

impl Display for BrailleError {
    fn fmt(&self, f: &mut Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::InvalidDimensions => write!(f, "invalid input dimensions"),
            Self::InvalidWidth => write!(f, "width must be > 0"),
        }
    }
}

impl Error for BrailleError {}

#[derive(Debug, Clone)]
pub struct RenderSettings {
    pub cols: usize,
    pub threshold: u8,
    pub invert: bool,
}

impl Default for RenderSettings {
    fn default() -> Self {
        Self {
            cols: 120,
            threshold: 150,
            invert: false,
        }
    }
}

pub fn gray_to_braille(
    gray: &[u8],
    src_w: usize,
    src_h: usize,
    settings: &RenderSettings,
) -> Result<String, BrailleError> {
    if src_w == 0 || settings.cols == 0 {
        return Err(BrailleError::InvalidWidth);
    }
    if gray.len() != src_w * src_h || src_h == 0 {
        return Err(BrailleError::InvalidDimensions);
    }

    let out_px_w = settings.cols * 2;
    let mut out_px_h = ((src_h as f64 / src_w as f64) * out_px_w as f64 * 0.5).round() as usize;
    out_px_h = out_px_h.max(4);
    out_px_h -= out_px_h % 4;
    if out_px_h == 0 {
        out_px_h = 4;
    }

    let mut lines: Vec<String> = Vec::new();

    for by in (0..out_px_h).step_by(4) {
        let mut line = String::with_capacity(settings.cols);
        for bx in (0..out_px_w).step_by(2) {
            let mut code = 0u8;

            let on = |x: usize, y: usize| -> bool {
                let sx = x * src_w / out_px_w;
                let sy = y * src_h / out_px_h;
                let v = gray[sy * src_w + sx];
                let dark = v < settings.threshold;
                if settings.invert { !dark } else { dark }
            };

            if on(bx, by) {
                code |= 0x01;
            }
            if on(bx, by + 1) {
                code |= 0x02;
            }
            if on(bx, by + 2) {
                code |= 0x04;
            }
            if on(bx + 1, by) {
                code |= 0x08;
            }
            if on(bx + 1, by + 1) {
                code |= 0x10;
            }
            if on(bx + 1, by + 2) {
                code |= 0x20;
            }
            if on(bx, by + 3) {
                code |= 0x40;
            }
            if on(bx + 1, by + 3) {
                code |= 0x80;
            }

            if code == 0 {
                line.push(' ');
            } else {
                line.push(char::from_u32(0x2800 + code as u32).unwrap_or(' '));
            }
        }
        while line.ends_with(' ') {
            line.pop();
        }
        lines.push(line);
    }

    Ok(lines.join("\n"))
}
