export type Course = {
  id: string;
  title: string;
  description: string;
  credits: number;
  isElective: boolean;
  likes: number;
  level: "beginner" | "intermediate" | "advanced";
  lessonsCount: number;
  durationSeconds: number;
  enrolledCount: number;
  ratingAverage: number;
  ratingCount: number;
  tags: string[];
};

export type Enrollment = { id: number; courseId: string; studentName: string };

function apiUrl() {
  const url = process.env.API_URL;
  if (!url) throw new Error("API_URL is not set");
  return url;
}

export async function getCourses(): Promise<Course[]> {
  const res = await fetch(`${apiUrl()}/courses`, { cache: "no-store", signal: AbortSignal.timeout(5000) });
  if (!res.ok) throw new Error(`API error: ${res.status}`);
  return res.json();
}
// 6 `getcourses` fetches data from an API, which returns an array of courses in JSON format. The function uses `fetch` to perform a GET request to the API and handles errors in the event that the request fails.

export async function getCourse(id: string): Promise<Course | undefined> {
  const res = await fetch(`${apiUrl()}/courses/${encodeURIComponent(id)}`, { cache: "no-store", signal: AbortSignal.timeout(5000) });
  if (res.status === 404) return undefined;
  if (!res.ok) throw new Error(`API error: ${res.status}`);
  return res.json();
}
// 7 Fetching data from the GetCourse API returns `undefined` if a course is not found.
