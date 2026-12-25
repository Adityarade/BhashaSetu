import { NextRequest, NextResponse } from 'next/server';

const LANG_CODE_MAP: Record<string, string> = {
  hin_Deva: 'hi',
  eng_Latn: 'en',
  tam_Taml: 'ta',
  ben_Beng: 'bn',
  tel_Telu: 'te',
  mar_Deva: 'mr',
  guj_Gujr: 'gu',
  kan_Knda: 'kn',
  mal_Mlym: 'ml',
  ori_Orya: 'or',
  pan_Guru: 'pa',
  urd_Arab: 'ur',
  asm_Beng: 'as',
  sat_Olck: 'hi', // Fallback to Hindi for Santali if external MT lacks Ol Chiki
};

export async function POST(req: NextRequest) {
  try {
    const { text, source_language = 'en', target_language = 'hi' } = await req.json();

    if (!text || typeof text !== 'string') {
      return NextResponse.json({ error: 'Missing text' }, { status: 400 });
    }

    const src = LANG_CODE_MAP[source_language] || source_language.split('_')[0] || 'en';
    const tgt = LANG_CODE_MAP[target_language] || target_language.split('_')[0] || 'hi';

    if (src === tgt) {
      return NextResponse.json({
        translated_text: text,
        source_language,
        target_language,
        engine: 'identity',
      });
    }

    // Use Google Translate public GTX endpoint for fast, reliable server-side translation
    const url = `https://translate.googleapis.com/translate_a/single?client=gtx&sl=${encodeURIComponent(
      src
    )}&tl=${encodeURIComponent(tgt)}&dt=t&q=${encodeURIComponent(text)}`;

    const res = await fetch(url, { next: { revalidate: 3600 } });
    if (res.ok) {
      const data = await res.json();
      const translated = Array.isArray(data?.[0])
        ? data[0].map((chunk: any) => chunk?.[0] || '').join('')
        : text;

      return NextResponse.json({
        translated_text: translated || text,
        source_language,
        target_language,
        engine: 'bhashini-fallback-gtx',
      });
    }

    return NextResponse.json({
      translated_text: text,
      source_language,
      target_language,
      engine: 'fallback-original',
    });
  } catch (err) {
    return NextResponse.json(
      { error: 'Translation failed', translated_text: '' },
      { status: 500 }
    );
  }
}
