import Link from "next/link";
import { Card, CardHeader, CardTitle, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { FavoriteButton } from "@/components/FavoriteButton";

export type CourseCardProps = { // Card, CardHeader, CardTitle, CardContent и Button вместо Див 
  id: string;
  title: string;
  description: string;
  credits: number;
  likes: number;
  level?: string;
  lessonsCount?: number;
  durationSeconds?: number;
  ratingAverage?: number;
  ratingCount?: number;
  tags?: string[];
};
// Добавлен ховер-эффект через
export default function CourseCard({
  id, 
  title,
  description,
  credits,
  likes,
  level,
  lessonsCount = 0,
  durationSeconds = 0,
  ratingAverage = 0,
  ratingCount = 0,
  tags = [],
}: CourseCardProps) {
  return (
      <Card className="h-full flex flex-col justify-between border border-border ring-0 hover:shadow-md hover:border-red-300 transition duration-200">
        <CardHeader> 
          <CardTitle className="text-lg font-bold leading-snug">
            {title}
          </CardTitle>
        </CardHeader>
        <CardContent className="flex flex-col gap-4 flex-1 justify-between">
          <p className="text-sm text-muted-foreground line-clamp-3">
            {description}
          </p>
          <Link href={`/courses/${id}`} className="font-semibold text-red-700 underline">Подробнее о курсе</Link>
          <p className="text-xs text-zinc-500">{level ? `${level} · ` : ""}{lessonsCount} видеоуроков · {Math.ceil(durationSeconds / 60)} мин.</p>
          {tags.length > 0 && <ul aria-label="Темы курса" className="flex flex-wrap gap-1.5">{tags.map((tag) => <li key={tag} className="rounded-full border border-red-100 bg-red-50 px-2 py-0.5 text-xs font-medium text-red-800">{tag}</li>)}</ul>}
          <p className="text-xs text-zinc-600" aria-label={`Оценка ${ratingAverage.toFixed(1)} из 5 по ${ratingCount} отзывам`}>★ {ratingAverage.toFixed(1)} · {ratingCount} отзывов</p>
          <div className="flex items-center justify-between pt-2 border-t border-border">
            <span className="text-sm font-semibold">{credits} credits</span>
            <Button variant="ghost" size="sm" className="pointer-events-none text-xs">
              ❤️ {likes}
            </Button>
          </div>
          <FavoriteButton courseId={id} />
        </CardContent>
      </Card>
  );
}
