import type { ReactNode } from 'react';
import {
  BadgeCheck,
  ExternalLink,
  FileText,
  HelpCircle,
  MapPin,
  Newspaper,
  Phone,
  Printer,
  ShieldCheck,
  Wallet,
  Wrench,
} from 'lucide-react';
import type { LanguageCode, SupportCase, SupportSource } from '../types/contract';
import { PhotoButton } from './PhotoButton';

type Lang = 'ta' | 'hi' | 'en';

const LABELS: Record<Lang, Record<string, string>> = {
  ta: {
    openPage: 'அரசாங்க பேஜ ஓபன் பண்ணுங்க',
    photo: 'ஃபோட்டோ அனுப்புங்க',
    reason: 'பணம் நின்ன காரணம்',
    proof: 'இது எப்படி தெரிஞ்சுது',
    fix: 'என்ன பண்ணணும்',
    where: 'எங்க போகணும்',
    take: 'என்ன எடுத்துட்டு போகணும்',
    news: 'நியூஸ்',
    letter: 'குடுக்க வேண்டிய லெட்டர்',
    print: 'பிரிண்ட்',
    sources: 'இந்த தகவல் எங்க இருந்து வந்துச்சு',
    notProven: 'இன்னும் உறுதி ஆகல',
    maybe: 'இதுல ஒண்ணா இருக்கலாம்',
    practice: 'மாதிரி ரெக்கார்ட்',
    call: 'போன் பண்ணுங்க',
  },
  hi: {
    openPage: 'सरकारी पेज खोलिए',
    photo: 'फ़ोटो भेजिए',
    reason: 'पैसा रुकने की वजह',
    proof: 'ये कैसे पता चला',
    fix: 'क्या करना है',
    where: 'कहाँ जाना है',
    take: 'साथ क्या ले जाना है',
    news: 'ख़बर',
    letter: 'देने वाली चिट्ठी',
    print: 'प्रिंट',
    sources: 'ये जानकारी कहाँ से आई',
    notProven: 'अभी पक्का नहीं हुआ',
    maybe: 'इनमें से एक हो सकती है',
    practice: 'नमूना रिकॉर्ड',
    call: 'फ़ोन कीजिए',
  },
  en: {
    openPage: 'Open the official page',
    photo: 'Send a photo',
    reason: 'Why it stopped',
    proof: 'How we know',
    fix: 'What to do',
    where: 'Where to go',
    take: 'What to take',
    news: 'News',
    letter: 'Letter to hand over',
    print: 'Print',
    sources: 'Where this comes from',
    notProven: 'Not proven yet',
    maybe: 'It can still be one of these',
    practice: 'Practice record',
    call: 'Call',
  },
};

export function replyLang(language: LanguageCode | undefined): Lang {
  if (language === 'hi' || language === 'hinglish') return 'hi';
  if (language === 'en') return 'en';
  return 'ta';
}

interface Theme {
  cardSurface: string;
  subSurface: string;
  mutedText: string;
  accentBg: string;
}

interface SupportCaseCardProps {
  supportCase: SupportCase;
  language: LanguageCode | undefined;
  theme: Theme;
  onSendPhoto: (file: File) => void;
}

export function SupportCaseCard({ supportCase, language, theme, onSendPhoto }: SupportCaseCardProps) {
  const lang = replyLang(language);
  const label = LABELS[lang];
  const { cardSurface, subSurface, mutedText, accentBg } = theme;
  const page = supportCase.open_page;

  const checkActions = page && (
    <div className={`rounded-2xl border p-5 space-y-3 ${cardSurface}`}>
      <p className="text-base">{page.asks_for[lang]}</p>
      <div className="flex flex-wrap gap-3">
        <a
          href={page.url}
          target="_blank"
          rel="noopener noreferrer"
          className={`inline-flex items-center gap-2 px-5 py-3 rounded-full text-sm font-medium ${accentBg}`}
        >
          <ExternalLink className="w-4 h-4" />
          {label.openPage}
        </a>
        <PhotoButton label={label.photo} onPick={onSendPhoto} className={`px-5 py-3 ${subSurface}`} />
      </div>
    </div>
  );

  if (supportCase.proven === undefined) return checkActions || null;

  const heading = (
    <div className="flex flex-wrap items-center gap-2">
      <span className="text-base font-medium">{supportCase.about}</span>
      {supportCase.place && <span className={`text-sm ${mutedText}`}>{supportCase.place}</span>}
      {supportCase.record?.practice && (
        <span className="ml-auto px-2.5 py-1 rounded-full text-xs bg-[#F59E0B]/15 text-[#F59E0B]">
          {label.practice} {supportCase.record.number}
        </span>
      )}
    </div>
  );

  if (!supportCase.proven) {
    return (
      <div className="space-y-4">
        <div className={`rounded-2xl border p-6 space-y-4 ${cardSurface}`}>
          {heading}
          <Part icon={<HelpCircle className="w-5 h-5 text-[#F59E0B]" />} title={label.notProven}>
            <p className={`text-sm ${mutedText}`}>{label.maybe}</p>
          </Part>
          {supportCase.still_possible?.map((item) => (
            <div key={item.reason} className={`rounded-xl border p-4 space-y-1.5 ${subSurface}`}>
              <p className="text-base font-medium">{item.reason}</p>
              <p className="text-sm leading-relaxed">{item.how_to_be_sure}</p>
            </div>
          ))}
          {supportCase.phone && (
            <a
              href={`tel:${supportCase.phone}`}
              className={`inline-flex items-center gap-2 px-4 py-2.5 rounded-full border text-sm ${subSurface}`}
            >
              <Phone className="w-4 h-4" />
              {label.call}: {supportCase.phone}
            </a>
          )}
        </div>
        {checkActions}
        <LiveNews supportCase={supportCase} title={label.news} theme={theme} />
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className={`rounded-2xl border p-6 space-y-6 ${cardSurface}`}>
        {heading}

        <Part icon={<BadgeCheck className="w-5 h-5 text-[#22C55E]" />} title={label.reason}>
          <p className="text-lg leading-relaxed">{supportCase.reason}</p>
        </Part>

        <Part icon={<ShieldCheck className="w-5 h-5 text-[#22C55E]" />} title={label.proof}>
          <p className="text-base leading-relaxed">{supportCase.how_we_know}</p>
        </Part>

        <Part icon={<Wrench className="w-5 h-5 text-[#E8622C]" />} title={label.fix}>
          <ol className="space-y-3">
            {supportCase.fix?.map((step, index) => (
              <li key={step} className="flex gap-3 text-base leading-relaxed">
                <span
                  className={`w-7 h-7 shrink-0 rounded-full flex items-center justify-center text-sm font-medium ${accentBg}`}
                >
                  {index + 1}
                </span>
                <span>{step}</span>
              </li>
            ))}
          </ol>
        </Part>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-5">
          <Part icon={<MapPin className="w-5 h-5 text-[#E8622C]" />} title={label.where}>
            <p className="text-base">{supportCase.where_to_go}</p>
          </Part>
          {supportCase.take_with_you && supportCase.take_with_you.length > 0 && (
            <Part icon={<Wallet className="w-5 h-5 text-[#E8622C]" />} title={label.take}>
              <ul className="flex flex-wrap gap-2">
                {supportCase.take_with_you.map((paper) => (
                  <li key={paper} className={`px-3 py-1.5 rounded-full border text-sm ${subSurface}`}>
                    {paper}
                  </li>
                ))}
              </ul>
            </Part>
          )}
        </div>
      </div>

      {supportCase.news && (
        <div className={`rounded-2xl border p-6 space-y-3 ${cardSurface}`}>
          <Part icon={<Newspaper className="w-5 h-5 text-[#E8622C]" />} title={label.news}>
            <p className="text-base leading-relaxed">{supportCase.news.text}</p>
          </Part>
          <SourceLinks sources={supportCase.news.sources} mutedText={mutedText} />
        </div>
      )}
      <LiveNews supportCase={supportCase} title={label.news} theme={theme} />

      {supportCase.letter && (
        <div className="rounded-2xl bg-white text-[#141413] border border-black/15 p-6 space-y-4 shadow-xl">
          <div className="flex items-center justify-between gap-3">
            <span className="inline-flex items-center gap-2 text-sm font-medium">
              <FileText className="w-5 h-5 text-[#D44E1A]" />
              {label.letter}
            </span>
            <button
              type="button"
              onClick={() => window.print()}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-full bg-[#141413] text-white text-sm font-medium cursor-pointer"
            >
              <Printer className="w-4 h-4" />
              {label.print}
            </button>
          </div>
          <p id="printable-letter" className="whitespace-pre-line text-base leading-relaxed">
            {supportCase.letter}
          </p>
        </div>
      )}

      {supportCase.sources && supportCase.sources.length > 0 && (
        <div className={`rounded-2xl border p-5 space-y-2 ${cardSurface}`}>
          <p className={`text-sm ${mutedText}`}>{label.sources}</p>
          <SourceLinks sources={supportCase.sources} mutedText={mutedText} />
        </div>
      )}
      <p className={`text-sm leading-relaxed ${mutedText}`}>{supportCase.notice}</p>
    </div>
  );
}

function Part({ icon, title, children }: { icon: ReactNode; title: string; children: ReactNode }) {
  return (
    <section className="space-y-2">
      <h3 className="flex items-center gap-2 text-sm font-medium">
        {icon}
        {title}
      </h3>
      {children}
    </section>
  );
}

function LiveNews({
  supportCase,
  title,
  theme,
}: {
  supportCase: SupportCase;
  title: string;
  theme: Theme;
}) {
  if (!supportCase.live_news || supportCase.live_news.length === 0) return null;
  return (
    <div className={`rounded-2xl border p-6 space-y-4 ${theme.cardSurface}`}>
      <Part icon={<Newspaper className="w-5 h-5 text-[#E8622C]" />} title={title}>
        <ul className="space-y-4">
          {supportCase.live_news.map((item) => (
            <li key={`${item.url}${item.text}`} className="space-y-1">
              <p className="text-base leading-relaxed">{item.text}</p>
              <SourceLinks
                sources={[{ name: item.source, url: item.url, published: item.published }]}
                mutedText={theme.mutedText}
              />
            </li>
          ))}
        </ul>
      </Part>
    </div>
  );
}

function SourceLinks({ sources, mutedText }: { sources: SupportSource[]; mutedText: string }) {
  return (
    <ul className="space-y-1.5">
      {sources.map((source) => (
        <li key={source.url} className="text-sm">
          <a
            href={source.url}
            target="_blank"
            rel="noopener noreferrer"
            className="underline underline-offset-4 decoration-[#E8622C]/60 hover:decoration-[#E8622C]"
          >
            {source.name}
          </a>
          {source.published && <span className={`ml-2 ${mutedText}`}>{source.published}</span>}
        </li>
      ))}
    </ul>
  );
}
