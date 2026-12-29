"use client";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { PostEditor } from "@/components/PostEditor";
import { Shell } from "@/components/Shell";
import { call } from "@/lib/api";
import { toInput } from "@/lib/posts";
import type { Post } from "@/lib/types";

export default function EditPostPage() {
  const { id } = useParams<{ id: string }>();
  const [post, setPost] = useState<Post | null>(null);
  const [error, setError] = useState("");
  // Chỉ tải một lần, để không ghi đè phần đang sửa
  useEffect(() => { call<Post>(`/posts/${encodeURIComponent(id)}`).then(setPost, (e: Error) => setError(e.message)); }, [id]);
  return (
    <Shell><div className="scroll"><div className="column">
      {post ? <PostEditor id={post.id} initial={toInput(post)} version={post.updated_at} /> : <p className="empty">{error || "Đang tải"}</p>}
    </div></div></Shell>
  );
}
