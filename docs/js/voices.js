/* Krittika Voice Studio — Web Edition
 * voices.js : Indian & Hindu voice catalogue, emotions, examples.
 * (Same Microsoft neural voice IDs as the Android app; Hindu names & Namaste previews.)
 */
(function () {
  'use strict';
  var KAV = (window.KAV = window.KAV || {});

  /* Emotion → [rate +%, pitch +Hz, volume +%]  (same table as studio.py) */
  KAV.EMOTIONS = {
    Normal: [0, 0, 0], Happy: [5, 12, 0], Excited: [14, 18, 5], Sad: [-14, -10, -5],
    Angry: [8, -6, 12], Fearful: [10, 14, 0], Surprised: [8, 20, 5], Sarcastic: [-5, 6, 0],
    Curious: [0, 10, 0], Serious: [-6, -10, 0], Shouting: [6, 4, 30], Disgusted: [-8, -14, 0]
  };
  KAV.EMOTION_ORDER = ['Normal', 'Happy', 'Excited', 'Sad', 'Angry', 'Fearful', 'Surprised',
    'Sarcastic', 'Curious', 'Serious', 'Shouting', 'Disgusted'];
  KAV.EMOTION_EMOJI = {
    Normal: '😐', Happy: '😊', Excited: '🤩', Sad: '😢', Angry: '😠', Fearful: '😨',
    Surprised: '😲', Sarcastic: '😏', Curious: '🤔', Serious: '🧐', Shouting: '📣', Disgusted: '🤢'
  };
  KAV.EMOTION_BN = {
    Normal: 'স্বাভাবিক', Happy: 'আনন্দিত', Excited: 'উৎসাহিত', Sad: 'দুঃখিত', Angry: 'রাগান্বিত',
    Fearful: 'ভীত', Surprised: 'বিস্মিত', Sarcastic: 'ব্যঙ্গস্বর', Curious: 'কৌতূহলী',
    Serious: 'গম্ভীর', Shouting: 'চিৎকার', Disgusted: 'ঘৃণাভরা'
  };
  /* Fish Audio emotion markers (added in front of the text, like the app). */
  KAV.FISH_TAGS = {
    Happy: '[happy]', Excited: '[excited]', Sad: '[sad]', Angry: '[angry]', Fearful: '[fearful]',
    Surprised: '[surprised]', Sarcastic: '[sarcastic]', Curious: '[curious]', Serious: '[serious]',
    Shouting: '[shouting]', Disgusted: '[disgusted]'
  };

  KAV.SPEAKERS_MAX = 20;
  KAV.CHAR_LIMIT = 200000;      // script length guard (same as the app)
  KAV.IMPORT_MAX = 300 * 1024;  // TXT/MD import guard
  KAV.MUSIC_MAX = 25 * 1024 * 1024;
  KAV.HISTORY_MAX = 30;

  KAV.GROUPS = [
    '🇧🇩 বাংলা (বাংলাদেশ)',
    '🇮🇳 বাংলা (ভারত)',
    '🇮🇳 Indian English',
    '🇺🇸 English (US)',
    '🇬🇧 English (UK)',
    '🇮🇳 हिन्दी (Hindi)'
  ];

  function V(group, id, locale, gender, name, desc, preview) {
    return {
      group: group, id: id, locale: locale, gender: gender, name: name, desc: desc,
      preview: preview, relay: id + ' - ' + locale + ' (' + gender + ')'
    };
  }

  /* 21 Indian & Hindu voices — all present in the free Edge TTS relay. */
  KAV.VOICES = [
    V(KAV.GROUPS[0], 'bn-BD-NabanitaNeural', 'bn-BD', 'Female', 'মেঘনা', 'Female (Bangladesh)',
      'নমস্কার! আমি মেঘনা, আপনার স্ক্রিপ্ট আমি পড়ে শোনাব।'),
    V(KAV.GROUPS[0], 'bn-BD-PradeepNeural', 'bn-BD', 'Male', 'অর্জুন', 'Male (Bangladesh)',
      'নমস্কার! আমি অর্জুন, আপনার স্ক্রিপ্ট আমি পড়ে শোনাব।'),
    V(KAV.GROUPS[1], 'bn-IN-TanishaaNeural', 'bn-IN', 'Female', 'তুলসী', 'Female (India)',
      'নমস্কার! আমি তুলসী, আপনার স্ক্রিপ্ট আমি পড়ে শোনাব।'),
    V(KAV.GROUPS[1], 'bn-IN-BashkarNeural', 'bn-IN', 'Male', 'মাধব', 'Male (India)',
      'নমস্কার! আমি মাধব, আপনার স্ক্রিপ্ট আমি পড়ে শোনাব।'),
    V(KAV.GROUPS[2], 'en-IN-NeerjaNeural', 'en-IN', 'Female', 'নীরজা', 'Female (India)',
      'Namaste! I\'m Neerja. I\'ll read your script in a clear Indian English voice.'),
    V(KAV.GROUPS[2], 'en-IN-PrabhatNeural', 'en-IN', 'Male', 'প্রভাত', 'Male (India)',
      'Namaste! I\'m Prabhat. I\'ll read your script in a clear Indian English voice.'),
    V(KAV.GROUPS[2], 'en-IN-NeerjaExpressiveNeural', 'en-IN', 'Female', 'ভারতী', 'Female (India, Expressive)',
      'Namaste! I\'m Bharati. I\'ll bring your script alive in expressive Indian English.'),
    V(KAV.GROUPS[3], 'en-US-ChristopherNeural', 'en-US', 'Male', 'Arjun', 'Male (US)',
      'Namaste! I\'m Arjun. I\'ll read your script in a clear, natural voice.'),
    V(KAV.GROUPS[3], 'en-US-AndrewNeural', 'en-US', 'Male', 'Vihaan', 'Male (US)',
      'Namaste! I\'m Vihaan. I\'ll read your script in a clear, natural voice.'),
    V(KAV.GROUPS[3], 'en-US-BrianNeural', 'en-US', 'Male', 'Rudra', 'Male (US)',
      'Namaste! I\'m Rudra. I\'ll read your script in a clear, natural voice.'),
    V(KAV.GROUPS[3], 'en-US-EricNeural', 'en-US', 'Male', 'Ishaan', 'Male (US)',
      'Namaste! I\'m Ishaan. I\'ll read your script in a calm, clear voice.'),
    V(KAV.GROUPS[3], 'en-US-GuyNeural', 'en-US', 'Male', 'Aarav', 'Male (US)',
      'Namaste! I\'m Aarav. I\'ll read your script in a clear, natural voice.'),
    V(KAV.GROUPS[3], 'en-US-AriaNeural', 'en-US', 'Female', 'Ananya', 'Female (US)',
      'Namaste! I\'m Ananya. I\'ll read your script in a clear, natural voice.'),
    V(KAV.GROUPS[3], 'en-US-AvaNeural', 'en-US', 'Female', 'Diya', 'Female (US)',
      'Namaste! I\'m Diya. I\'ll read your script in a clear, natural voice.'),
    V(KAV.GROUPS[3], 'en-US-EmmaNeural', 'en-US', 'Female', 'Tara', 'Female (US)',
      'Namaste! I\'m Tara. I\'ll read your script in a warm, natural voice.'),
    V(KAV.GROUPS[3], 'en-US-JennyNeural', 'en-US', 'Female', 'Meera', 'Female (US)',
      'Namaste! I\'m Meera. I\'ll read your script in a clear, natural voice.'),
    V(KAV.GROUPS[3], 'en-US-MichelleNeural', 'en-US', 'Female', 'Kavya', 'Female (US)',
      'Namaste! I\'m Kavya. I\'ll read your script in a clear, natural voice.'),
    V(KAV.GROUPS[4], 'en-GB-OliverNeural', 'en-GB', 'Male', 'Rohan', 'Male (UK)',
      'Namaste! I\'m Rohan. I\'ll read your script in a clear British voice.'),
    V(KAV.GROUPS[4], 'en-GB-HollieNeural', 'en-GB', 'Female', 'Priya', 'Female (UK)',
      'Namaste! I\'m Priya. I\'ll read your script in a clear British voice.'),
    V(KAV.GROUPS[5], 'hi-IN-MadhurNeural', 'hi-IN', 'Male', 'आर्यन', 'Male (India)',
      'नमस्ते! मैं आर्यन हूँ, मैं आपकी स्क्रिप्ट पढ़कर सुनाऊँगा।'),
    V(KAV.GROUPS[5], 'hi-IN-SwaraNeural', 'hi-IN', 'Female', 'सीता', 'Female (India)',
      'नमस्ते! मैं सीता हूँ, मैं आपकी स्क्रिप्ट पढ़कर सुनाऊँगी।')
  ];

  KAV.FISH_LABEL = '🐟 Fish Audio (আপনার ভয়েস)';
  KAV.FISH_PREVIEW = 'নমস্কার! এটি আমার Fish Audio কণ্ঠের একটি নমুনা।';

  /* Example scripts shown by the “উদাহরণ” buttons. */
  KAV.EXAMPLES = {
    bnSingle: 'নমস্কার! স্বাগতম Krittika Voice Studio-তে। এখানে আপনার লেখা বাংলা স্ক্রিপ্ট টাইপ করলেই ভারতীয় ও হিন্দু কণ্ঠে তা শোনা যাবে।\n\n[pause=500] আজকের এই সুন্দর সকালে আমি আপনাদের সবাইকে জানাই আন্তরিক শুভেচ্ছা। [pause=500] ভারতবর্ষের সংস্কৃতি ও ঐতিহ্য যেমন বৈচিত্র্যময়, তেমনই আমাদের ভাষাও মধুর।',
    dialogue: 'মেঘনা: নমস্কার! আপনি কেমন আছেন?\nঅর্জুন: নমস্কার! আমি ভালো আছি, ধন্যবাদ। আপনি কেমন আছেন?\nমেঘনা: আমিও ভালো আছি। আজ আমরা শুনব একটি ছোট গল্প।\nঅর্জুন: গল্পটা শুনতে আমি তো খুবই উৎসুক!\nমেঘনা: তবে শুনুন—এক গ্রামে অর্জুন নামে এক ছেলে ছিল। সে প্রতিদিন সকালে মন্দিরে দীপ জ্বালিয়ে পড়াশোনা করত।',
    hindi: 'नमस्ते! स्वागत है Krittika Voice Studio में। [pause=500] भारत की संस्कृति और भाषा दोनों ही अद्भुत हैं। आइए, अपने विचारों को एक सुंदर आवाज़ में बदलें।',
    hindiDialogue: 'आर्यन: नमस्ते! आप कैसे हैं?\nसीता: नमस्ते! मैं ठीक हूँ, धन्यवाद।\nआर्यन: भारत की संस्कृति और भाषा दोनों ही अद्भुत हैं।',
    english: 'Namaste! Welcome to Krittika Voice Studio. [pause=500] Type your script here and hear it in warm Indian and Hindu voices. May your words reach every heart.'
  };
})();
