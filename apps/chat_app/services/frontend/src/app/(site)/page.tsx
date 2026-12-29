'use client'

import Link from 'next/link'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { MessageSquare, Archive, Map, Mic, Sparkles, Shield, Zap, History } from 'lucide-react'

export default function HomePage() {
  const features = [
    {
      title: 'Акылдуу чат',
      description:
        'ИИ менен табигый тилде баарлашыңыз. Документтер, фактылар жана Кыргызстандын тарыхый окуялары жөнүндө сураңыз.',
      href: '/chat',
      hrefLabel: 'Чатка өтүү',
      icon: MessageSquare,
      iconWrapClassName: 'bg-amber-100',
      iconClassName: 'text-amber-700'
    },
    {
      title: 'Документтер архиви',
      description:
        'Кыргызстандын тарыхына жана маданиятына тиешелүү архивдик материалдардын, фактылардын чоң базасына кирүү мүмкүнчүлүгү.',
      href: '/archive',
      hrefLabel: 'Архивди ачуу',
      icon: Archive,
      iconWrapClassName: 'bg-amber-100',
      iconClassName: 'text-amber-700'
    },
    {
      title: 'Интерактивдүү карта',
      description:
        'Географиялык маалыматтарды, тарыхый жерлерди жана маданий объекттерди картадан визуалдык түрдө көрүңүз.',
      href: '/map',
      hrefLabel: 'Картаны көрүү',
      icon: Map,
      iconWrapClassName: 'bg-amber-100',
      iconClassName: 'text-amber-700'
    },
    {
      title: 'Үн аркылуу баарлашуу',
      description:
        'ArchiveGPT менен үн аркылуу сүйлөшүңүз. Суроолоруңузду бериңиз жана үн менен жооп алыңыз.',
      href: '/voice-chat',
      hrefLabel: 'Сүйлөшүүнү баштоо',
      icon: Mic,
      iconWrapClassName: 'bg-amber-100',
      iconClassName: 'text-amber-700'
    },
    {
      title: 'Ишенимдүү коргоо',
      description:
        'Сиздин маалыматтар заманбап шифрлөө технологиялары менен корголгон. Бардык байланыштар купуя жана коопсуз.',
      icon: Shield,
      iconWrapClassName: 'bg-emerald-100',
      iconClassName: 'text-emerald-700'
    },
    {
      title: 'Тез жооптор',
      description:
        'Күчтүү ИИ-моделдери реалдуу убакыт режиминде суроолоруңузга так жана тез жооп берүүнү камсыз кылат.',
      icon: Zap,
      iconWrapClassName: 'bg-sky-100',
      iconClassName: 'text-sky-700'
    }
  ] as const

  return (
    <div className="min-h-screen overflow-x-clip bg-[radial-gradient(80rem_80rem_at_20%_-10%,rgba(245,158,11,0.18),transparent_60%),radial-gradient(70rem_70rem_at_90%_10%,rgba(56,189,248,0.12),transparent_55%),linear-gradient(to_bottom_right,rgba(255,251,235,0.55),transparent_30%,rgba(239,246,255,0.35))]">
      {/* Top bar */}
      <header className="sticky top-0 z-10 border-b bg-background/70 backdrop-blur supports-[backdrop-filter]:bg-background/55">
        <div className="container flex h-16 items-center justify-between">
          <Link href="/" className="flex items-center gap-2">
            <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-amber-700 text-white shadow-sm">
              <History className="h-5 w-5" />
            </span>
            <span className="font-bold tracking-tight text-base sm:text-lg">ArchiveGPT</span>
          </Link>

          <nav className="hidden items-center gap-6 text-sm text-muted-foreground sm:flex">
            <Link href="/chat" className="hover:text-foreground">
              Чат
            </Link>
            <Link href="/archive" className="hover:text-foreground">
              Архив
            </Link>
            <Link href="/map" className="hover:text-foreground">
              Карта
            </Link>
          </nav>

          <div className="flex items-center gap-3">
            <Button
              variant="outline"
              asChild
              className="hidden border-amber-700/40 text-amber-800 hover:bg-amber-50 sm:inline-flex"
            >
              <Link href="/archive">
                <Archive className="mr-2 h-4 w-4" />
                Архив
              </Link>
            </Button>
            <Button asChild className="bg-amber-700 text-white hover:bg-amber-800">
              <Link href="/chat">
                <MessageSquare className="mr-2 h-4 w-4" />
                Чатты баштоо
              </Link>
            </Button>
          </div>
        </div>
      </header>

      {/* Hero */}
      <section className="relative overflow-hidden">
        <div className="container py-20 sm:py-28">
          <div className="mx-auto max-w-4xl text-center">
            <div className="mb-7 flex justify-center">
              <Badge
                variant="secondary"
                className="rounded-full border border-amber-200/60 bg-white/60 px-4 py-2 text-sm text-amber-900 shadow-sm backdrop-blur"
              >
                <Sparkles className="mr-2 h-4 w-4 text-amber-700" />
                ArchiveGPT — Санариптик Архив Ассистенти
              </Badge>
            </div>

            <h1 className="text-balance text-4xl font-extrabold tracking-tight text-foreground sm:text-6xl lg:text-7xl">
              Кыргызстандын тарыхы жана
              <span className="block bg-gradient-to-r from-amber-700 via-orange-600 to-rose-600 bg-clip-text text-transparent">
                документтери боюнча ИИ-жардамчы
              </span>
            </h1>

            <p className="mx-auto mt-6 max-w-2xl text-pretty text-lg leading-8 text-muted-foreground">
              ArchiveGPT — архивдик документтер, тарыхый фактылар жана Кыргызстандын мурастары менен иштөөгө багытталган
              ИИ. Суроо бериңиз, документтерди талдаңыз жана так жоопторду алыңыз.
            </p>

            <div className="mt-10 flex flex-col items-stretch justify-center gap-3 sm:flex-row sm:items-center sm:gap-4">
              <Button asChild size="lg" className="bg-amber-700 px-8 text-white hover:bg-amber-800">
                <Link href="/chat">
                  <MessageSquare className="mr-2 h-5 w-5" />
                  Чатты баштоо
                </Link>
              </Button>
              <Button
                variant="outline"
                asChild
                size="lg"
                className="border-amber-700/40 px-8 text-amber-900 hover:bg-amber-50"
              >
                <Link href="/archive">
                  <Archive className="mr-2 h-5 w-5" />
                  Архивди көрүү
                </Link>
              </Button>
            </div>
          </div>

          {/* Ambient decorations */}
          <div className="pointer-events-none absolute inset-x-0 -top-40 -z-10 transform-gpu overflow-hidden blur-3xl sm:-top-80">
            <div className="relative left-[calc(50%-11rem)] aspect-[1155/678] w-[36.125rem] -translate-x-1/2 rotate-[30deg] bg-gradient-to-tr from-amber-200 to-rose-200 opacity-30 sm:left-[calc(50%-30rem)] sm:w-[72.1875rem]" />
          </div>
          <div className="pointer-events-none absolute inset-0 -z-10 opacity-[0.05] [background-image:radial-gradient(#000_1px,transparent_1px)] [background-size:18px_18px]" />
        </div>
      </section>

      {/* Features */}
      <section className="border-y bg-white/45 backdrop-blur-sm">
        <div className="container py-16 sm:py-20">
          <div className="mx-auto max-w-2xl text-center">
            <h2 className="text-3xl font-bold tracking-tight text-foreground sm:text-4xl">ArchiveGPT мүмкүнчүлүктөрү</h2>
            <p className="mt-6 text-lg leading-8 text-muted-foreground">
              Архивдик маалыматтар жана документтер менен иштөө үчүн заманбап куралдар топтому
            </p>
          </div>

          <div className="mx-auto mt-12 grid max-w-2xl grid-cols-1 gap-6 sm:mt-14 sm:gap-8 lg:mx-0 lg:max-w-none lg:grid-cols-3">
            {features.map((feature) => {
              const Icon = feature.icon
              return (
                <Card
                  key={feature.title}
                  className="group relative overflow-hidden border-amber-100/70 bg-background/80 transition-all hover:-translate-y-1 hover:shadow-xl"
                >
                  <div className="pointer-events-none absolute inset-0 opacity-0 transition-opacity group-hover:opacity-100">
                    <div className="absolute -right-24 -top-24 h-56 w-56 rounded-full bg-gradient-to-br from-amber-300/25 to-rose-300/20 blur-2xl" />
                  </div>
                  <CardHeader className="relative">
                    <div
                      className={`flex h-12 w-12 items-center justify-center rounded-xl shadow-sm ${feature.iconWrapClassName}`}
                    >
                      <Icon className={`h-6 w-6 ${feature.iconClassName}`} />
                    </div>
                    <CardTitle className="mt-4">{feature.title}</CardTitle>
                    <CardDescription className="text-base">{feature.description}</CardDescription>
                  </CardHeader>
                  {feature.href ? (
                    <CardContent className="relative">
                      <Link
                        href={feature.href}
                        className="inline-flex items-center font-semibold text-amber-800 hover:underline"
                      >
                        {feature.hrefLabel}{' '}
                        <span className="ml-2 transition-transform group-hover:translate-x-0.5">→</span>
                      </Link>
                    </CardContent>
                  ) : null}
                </Card>
              )
            })}
          </div>
        </div>
      </section>

      {/* CTA */}
      <section className="relative overflow-hidden bg-gradient-to-br from-amber-950 via-amber-900 to-stone-950 text-white">
        <div className="container py-20 sm:py-24">
          <div className="mx-auto max-w-4xl text-center">
            <h2 className="text-3xl font-bold tracking-tight sm:text-4xl">
              ArchiveGPT менен иштөөнү баштоого даярсызбы?
            </h2>
            <p className="mx-auto mt-6 max-w-2xl text-lg leading-8 text-amber-100/90">
              Кыргызстандын тарыхын жана маданиятын изилдөө үчүн ArchiveGPT колдонгон миңдеген колдонуучуларга кошулуңуз.
            </p>
            <div className="mt-10 flex items-center justify-center gap-x-6">
              <Button asChild size="lg" className="bg-white px-8 text-amber-950 hover:bg-amber-50">
                <Link href="/chat">
                  <MessageSquare className="mr-2 h-5 w-5" />
                  Азыр баштоо
                </Link>
              </Button>
            </div>
          </div>
        </div>
        <div className="pointer-events-none absolute inset-0 opacity-40 [mask-image:radial-gradient(40rem_28rem_at_center,black,transparent)]">
          <div className="absolute -left-24 top-10 h-72 w-72 rounded-full bg-amber-500/30 blur-3xl" />
          <div className="absolute -right-24 bottom-10 h-72 w-72 rounded-full bg-rose-500/20 blur-3xl" />
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t bg-muted/30">
        <div className="container py-12">
          <div className="grid grid-cols-1 gap-8 sm:grid-cols-2 lg:grid-cols-4">
            <div className="space-y-4">
              <div className="flex items-center gap-2">
                <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-amber-700 text-white shadow-sm">
                  <History className="h-5 w-5" />
                </div>
                <span className="text-xl font-bold tracking-tight">ArchiveGPT</span>
              </div>
              <p className="text-sm text-muted-foreground">
                Кыргызстандын документтери жана фактылары менен иштөө үчүн санариптик архивдик ассистент.
              </p>
            </div>

            <div className="space-y-4">
              <h3 className="font-semibold text-foreground">Продукт</h3>
              <ul className="space-y-2 text-sm text-muted-foreground">
                <li>
                  <Link href="/chat" className="hover:text-amber-700">
                    Чат
                  </Link>
                </li>
                <li>
                  <Link href="/archive" className="hover:text-amber-700">
                    Архив
                  </Link>
                </li>
                <li>
                  <Link href="/map" className="hover:text-amber-700">
                    Карта
                  </Link>
                </li>
                <li>
                  <Link href="/voice-chat" className="hover:text-amber-700">
                    Үн чат
                  </Link>
                </li>
              </ul>
            </div>

            <div className="space-y-4">
              <h3 className="font-semibold text-foreground">Биз жөнүндө</h3>
              <ul className="space-y-2 text-sm text-muted-foreground">
                <li>
                  <a href="#" className="hover:text-amber-700">
                    Долбоор тууралуу
                  </a>
                </li>
                <li>
                  <a href="#" className="hover:text-amber-700">
                    Байланыш
                  </a>
                </li>
                <li>
                  <a href="#" className="hover:text-amber-700">
                    Жардам
                  </a>
                </li>
              </ul>
            </div>

            <div className="space-y-4">
              <h3 className="font-semibold text-foreground">Укуктук маалымат</h3>
              <ul className="space-y-2 text-sm text-muted-foreground">
                <li>
                  <a href="#" className="hover:text-amber-700">
                    Купуялык саясаты
                  </a>
                </li>
                <li>
                  <a href="#" className="hover:text-amber-700">
                    Колдонуу шарттары
                  </a>
                </li>
              </ul>
            </div>
          </div>

          <div className="mt-10 border-t pt-8 text-center text-sm text-muted-foreground">
            <p>&copy; 2026 ArchiveGPT. Бардык укуктар корголгон.</p>
          </div>
        </div>
      </footer>
    </div>
  )
}