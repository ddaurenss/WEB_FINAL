import type { Metadata } from "next";
import Link from "next/link";
import "./globals.css";



export const metadata: Metadata = {
  title: "Course Catalog | WEB Final",
  description: "Каталог учебных курсов и видеоуроков",
};


export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="ru" className="font-sans">
      <body className="min-h-screen bg-slate-50/50 text-zinc-900 flex flex-col antialiased selection:bg-red-500 selection:text-white">
        <header className="sticky top-0 z-50 border-b border-red-100 bg-white/90 backdrop-blur-md shadow-xs">
          <nav className="max-w-6xl mx-auto px-4 sm:px-6 min-h-16 py-2 flex flex-wrap items-center justify-between gap-2">
            <Link href="/" className="flex items-center gap-2.5 group">
              <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-red-600 text-white font-black text-sm shadow-sm group-hover:scale-105 transition-transform">
                C
              </span>
              <span className="font-extrabold text-xl tracking-tight text-zinc-900">
                Course<span className="text-red-600">Catalog</span>
              </span>
            </Link>
            <div className="flex max-w-full flex-wrap justify-end gap-1 text-sm font-semibold tracking-wide">
              <Link href="/" className="inline-flex items-center rounded-md px-3 py-2 text-zinc-600 hover:bg-red-50 hover:text-red-600 focus-visible:outline-2 focus-visible:outline-red-600 transition-colors">
                Главная
              </Link>
              <Link href="/courses" className="inline-flex items-center rounded-md px-3 py-2 text-zinc-600 hover:bg-red-50 hover:text-red-600 focus-visible:outline-2 focus-visible:outline-red-600 transition-colors">
                Курсы
              </Link>
              <Link href="/filter" className="rounded-md px-3 py-2 hover:bg-red-50">Фильтр</Link>
              <Link href="/about" className="inline-flex items-center rounded-md px-3 py-2 text-zinc-600 hover:bg-red-50 hover:text-red-600 focus-visible:outline-2 focus-visible:outline-red-600 transition-colors">
                О проекте
              </Link>
              <Link href="/login" className="inline-flex items-center rounded-md px-3 py-2 text-zinc-600 hover:bg-red-50 hover:text-red-600 focus-visible:outline-2 focus-visible:outline-red-600 transition-colors">
                Войти
              </Link>
              <Link href="/register" className="inline-flex items-center rounded-md px-3 py-2 text-zinc-600 hover:bg-red-50 hover:text-red-600 focus-visible:outline-2 focus-visible:outline-red-600 transition-colors">Регистрация</Link>
              <Link href="/my-courses" className="inline-flex items-center rounded-md px-3 py-2 text-zinc-600 hover:bg-red-50 hover:text-red-600 focus-visible:outline-2 focus-visible:outline-red-600 transition-colors">Мои курсы</Link>
              <Link href="/verify" className="inline-flex items-center rounded-md px-3 py-2 text-zinc-600 hover:bg-red-50 hover:text-red-600 focus-visible:outline-2 focus-visible:outline-red-600 transition-colors">Проверить сертификат</Link>
              <Link href="/assistant" className="inline-flex items-center rounded-md px-3 py-2 text-zinc-600 hover:bg-red-50 hover:text-red-600 focus-visible:outline-2 focus-visible:outline-red-600 transition-colors">AI</Link>
              <Link href="/favorites" className="inline-flex items-center rounded-md px-3 py-2 text-zinc-600 hover:bg-red-50 hover:text-red-600 focus-visible:outline-2 focus-visible:outline-red-600 transition-colors">Избранное</Link>
              <Link href="/account" className="inline-flex items-center rounded-md px-3 py-2 text-zinc-600 hover:bg-red-50 hover:text-red-600 focus-visible:outline-2 focus-visible:outline-red-600 transition-colors">
                Профиль
              </Link>
            </div>
          </nav>
        </header>

        <main className="flex-1 max-w-6xl w-full mx-auto px-6 py-10">
          {children}
        </main>
      </body>
    </html>
  );
}
