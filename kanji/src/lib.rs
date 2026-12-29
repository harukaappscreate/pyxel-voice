//! Turns Japanese text with kanji into readings and accents. A thin wrapper that lets a
//! browser call jpreprocess (BSD-3-Clause) as WebAssembly.
//!
//! From JavaScript:
//! 1. write each file of the dictionary to the place that `reserve(slot, length)` returns
//! 2. open the dictionary with `open()` (0 means success)
//! 3. write a text as UTF-8 to `reserve(8, length)` and call `read()`
//! 4. take the result, one word on each line, from `result_ptr()` and `result_len()`

use std::cell::RefCell;

use jpreprocess::{DefaultTokenizer, JPreprocess};
use lindera_dictionary::dictionary::{
    character_definition::CharacterDefinition, connection_cost_matrix::ConnectionCostMatrix,
    metadata::Metadata, prefix_dictionary::PrefixDictionary, unknown_dictionary::UnknownDictionary,
    Dictionary,
};

/// 0: metadata.json, 1: char_def.bin, 2: matrix.mtx, 3: dict.trie, 4: dict.valsidx,
/// 5: dict.vals, 6: dict.wordsidx, 7: dict.words, 8: the text to read, 9: unk.bin
const SLOTS: usize = 10;
const TEXT: usize = 8;
const UNKNOWN: usize = 9;

#[derive(Default)]
struct State {
    slots: [Vec<u8>; SLOTS],
    engine: Option<JPreprocess<DefaultTokenizer>>,
    result: Vec<u8>,
}

thread_local! {
    static STATE: RefCell<State> = RefCell::new(State::default());
}

#[no_mangle]
pub extern "C" fn reserve(slot: usize, len: usize) -> *mut u8 {
    STATE.with_borrow_mut(|state| {
        state.slots[slot] = vec![0; len];
        state.slots[slot].as_mut_ptr()
    })
}

fn load(slots: &mut [Vec<u8>; SLOTS]) -> Result<Dictionary, String> {
    let mut take = |index: usize| std::mem::take(&mut slots[index]);
    let text = |error: lindera_dictionary::error::LinderaError| error.to_string();
    let metadata = Metadata::load(&take(0)).map_err(text)?;
    metadata.validate_format_version().map_err(text)?;
    Ok(Dictionary {
        metadata: metadata.into(),
        character_definition: CharacterDefinition::load(&take(1)).map_err(text)?.into(),
        connection_cost_matrix: ConnectionCostMatrix::load(take(2)).map_err(text)?.into(),
        prefix_dictionary: PrefixDictionary::load(take(3), take(4), take(5), take(6), take(7))
            .map_err(text)?
            .into(),
        unknown_dictionary: UnknownDictionary::load(&take(UNKNOWN)).map_err(text)?.into(),
    })
}

/// Opens the dictionary. 0 means success, 1 failure (the reason is in result).
#[no_mangle]
pub extern "C" fn open() -> i32 {
    STATE.with_borrow_mut(|state| match load(&mut state.slots) {
        Ok(dictionary) => {
            state.engine = Some(JPreprocess::with_dictionaries(dictionary, None));
            0
        }
        Err(error) => {
            state.result = error.into_bytes();
            1
        }
    })
}

/// Reads the text. One word on each line, separated by commas as in OpenJTalk.
#[no_mangle]
pub extern "C" fn read() -> i32 {
    STATE.with_borrow_mut(|state| {
        let text = String::from_utf8_lossy(&state.slots[TEXT]).into_owned();
        let Some(engine) = &state.engine else {
            state.result = b"dictionary is not open".to_vec();
            return 1;
        };
        match engine.run_frontend(&text) {
            Ok(lines) => {
                state.result = lines.join("\n").into_bytes();
                0
            }
            Err(error) => {
                state.result = error.to_string().into_bytes();
                1
            }
        }
    })
}

#[no_mangle]
pub extern "C" fn result_ptr() -> *const u8 {
    STATE.with_borrow(|state| state.result.as_ptr())
}

#[no_mangle]
pub extern "C" fn result_len() -> usize {
    STATE.with_borrow(|state| state.result.len())
}
