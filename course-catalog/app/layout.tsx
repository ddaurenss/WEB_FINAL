import type { Metadata } from "next";
import { connection } from "next/server";
import Link from "next/link";
import { ThemeToggle } from "@/components/ThemeToggle";
import "./globals.css";



export const metadata: Metadata = {
  title: "Course Catalog | WEB Final",
  description: "Каталог учебных курсов и видеоуроков",
};


export default async function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  // A fresh CSP nonce is generated for every request by proxy.ts.
  await connection();
  return (
    <html lang="ru" className="font-sans" suppressHydrationWarning>
      <head><meta name="darkreader-lock" /></head>
      <body className="min-h-screen bg-slate-50/50 text-zinc-900 flex flex-col antialiased selection:bg-red-500 selection:text-white">
        <header className="sticky top-0 z-50 border-b border-red-100 bg-white/90 backdrop-blur-md shadow-xs">
          <nav className="mx-auto flex w-full max-w-6xl flex-col gap-1 px-4 py-2 sm:px-6">
            <div className="flex items-center justify-between gap-3">
              <Link href="/" className="group flex shrink-0 items-center gap-2.5">
                <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-red-600 text-sm font-black text-white shadow-sm transition-transform group-hover:scale-105">
                  C
                </span>
                <span className="text-xl font-extrabold tracking-tight text-zinc-900">
                  Course<span className="text-red-600">Catalog</span>
                </span>
              </Link>
              <div className="flex shrink-0 flex-col items-end gap-0.5">
                <div className="flex items-center gap-2 whitespace-nowrap text-[11px] font-medium leading-tight tracking-normal">
                  <Link href="/login" className="inline-flex min-h-6 items-center rounded px-1 text-zinc-600 transition-colors hover:text-red-700 focus-visible:outline-2 focus-visible:outline-red-600">
                    Войти
                  </Link>
                  <Link href="/register" className="inline-flex min-h-6 items-center rounded px-1 text-zinc-600 transition-colors hover:text-red-700 focus-visible:outline-2 focus-visible:outline-red-600">
                    Регистрация
                  </Link>
                </div>
                <div className="flex items-center gap-1">
                  <Link href="/account" className="inline-flex items-center rounded-md px-2 py-1 text-sm font-semibold text-zinc-600 transition-colors hover:bg-red-50 hover:text-red-600 focus-visible:outline-2 focus-visible:outline-red-600">
                    Профиль
                  </Link>
                  <ThemeToggle />
                </div>
              </div>
            </div>
            <div className="flex w-full flex-wrap justify-end gap-x-1 gap-y-0 text-[13px] font-semibold tracking-wide sm:text-sm">
              <Link href="/" className="inline-flex items-center rounded-md px-2 py-1.5 text-zinc-600 transition-colors hover:bg-red-50 hover:text-red-600 focus-visible:outline-2 focus-visible:outline-red-600">Главная</Link>
              <Link href="/courses" className="inline-flex items-center rounded-md px-2 py-1.5 text-zinc-600 transition-colors hover:bg-red-50 hover:text-red-600 focus-visible:outline-2 focus-visible:outline-red-600">Курсы</Link>
              <Link href="/filter" className="inline-flex items-center rounded-md px-2 py-1.5 text-zinc-600 transition-colors hover:bg-red-50 hover:text-red-600 focus-visible:outline-2 focus-visible:outline-red-600">Фильтр</Link>
              <Link href="/about" className="inline-flex items-center rounded-md px-2 py-1.5 text-zinc-600 transition-colors hover:bg-red-50 hover:text-red-600 focus-visible:outline-2 focus-visible:outline-red-600">О проекте</Link>
              <Link href="/my-courses" className="inline-flex items-center rounded-md px-2 py-1.5 text-zinc-600 transition-colors hover:bg-red-50 hover:text-red-600 focus-visible:outline-2 focus-visible:outline-red-600">Мои курсы</Link>
              <Link href="/verify" className="inline-flex items-center rounded-md px-2 py-1.5 text-zinc-600 transition-colors hover:bg-red-50 hover:text-red-600 focus-visible:outline-2 focus-visible:outline-red-600">Проверить сертификат</Link>
              <Link href="/assistant" className="inline-flex items-center rounded-md px-2 py-1.5 text-zinc-600 transition-colors hover:bg-red-50 hover:text-red-600 focus-visible:outline-2 focus-visible:outline-red-600">AI</Link>
              <Link href="/favorites" className="inline-flex items-center rounded-md px-2 py-1.5 text-zinc-600 transition-colors hover:bg-red-50 hover:text-red-600 focus-visible:outline-2 focus-visible:outline-red-600">Избранное</Link>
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
