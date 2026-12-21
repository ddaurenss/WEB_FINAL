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
