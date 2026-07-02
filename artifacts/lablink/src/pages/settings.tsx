import { useState, useEffect } from "react";
import { useGetCurrentUser, useUpdateCurrentUser, getGetCurrentUserQueryKey } from "@workspace/api-client-react";
import { useQueryClient } from "@tanstack/react-query";
import Navbar from "@/components/Navbar";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useToast } from "@/hooks/use-toast";
import { User } from "lucide-react";

export default function Settings() {
  const { toast } = useToast();
  const qc = useQueryClient();
  const { data: user, isLoading } = useGetCurrentUser();
  const updateUser = useUpdateCurrentUser();

  const [form, setForm] = useState({ name: "", institution: "", department: "", position: "", researchInterests: "", avatarUrl: "" });
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (user) {
      setForm({
        name: user.name ?? "",
        institution: user.institution ?? "",
        department: user.department ?? "",
        position: user.position ?? "",
        researchInterests: user.researchInterests ?? "",
        avatarUrl: user.avatarUrl ?? "",
      });
    }
  }, [user]);

  const set = (k: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => {
    setForm(f => ({ ...f, [k]: e.target.value }));
  };

  async function handleSave(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    try {
      await updateUser.mutateAsync({ data: form });
      qc.invalidateQueries({ queryKey: getGetCurrentUserQueryKey() });
      toast({ title: "Profile updated!" });
    } catch {
      toast({ title: "Error", description: "Could not save profile.", variant: "destructive" });
    } finally {
      setSaving(false);
    }
  }

  const Field = ({ label, children }: { label: string; children: React.ReactNode }) => (
    <div>
      <label className="text-sm font-medium block mb-1.5">{label}</label>
      {children}
    </div>
  );

  return (
    <div className="min-h-screen bg-background">
      <Navbar />
      <div className="container mx-auto px-4 py-8 max-w-2xl">
        <h1 className="text-2xl font-bold mb-8">Account Settings</h1>

        {/* Avatar preview */}
        <div className="flex items-center gap-5 mb-8 p-6 bg-card border rounded-xl">
          {form.avatarUrl ? (
            <img src={form.avatarUrl} alt="Avatar" className="h-16 w-16 rounded-full object-cover" />
          ) : (
            <div className="h-16 w-16 rounded-full bg-primary/10 flex items-center justify-center">
              <User className="h-8 w-8 text-primary" />
            </div>
          )}
          <div>
            <div className="font-semibold">{form.name || "Your Name"}</div>
            <div className="text-sm text-muted-foreground">{user?.email}</div>
            {user?.verified && <div className="text-xs text-emerald-600 font-medium mt-1">Verified Researcher</div>}
          </div>
        </div>

        <form onSubmit={handleSave} className="bg-card border rounded-xl p-6 space-y-5">
          <h2 className="font-semibold text-lg border-b pb-3">Profile Information</h2>

          <Field label="Full Name">
            <Input value={form.name} onChange={set("name")} placeholder="Dr. Jane Smith" />
          </Field>
          <Field label="Avatar URL">
            <Input value={form.avatarUrl} onChange={set("avatarUrl")} placeholder="https://example.com/photo.jpg" />
          </Field>
          <div className="grid grid-cols-2 gap-5">
            <Field label="Institution">
              <Input value={form.institution} onChange={set("institution")} placeholder="MIT, Stanford, etc." />
            </Field>
            <Field label="Department">
              <Input value={form.department} onChange={set("department")} placeholder="Chemistry, Biology, etc." />
            </Field>
          </div>
          <Field label="Position / Title">
            <Input value={form.position} onChange={set("position")} placeholder="PhD Student, Post-doc, Professor, etc." />
          </Field>
          <Field label="Research Interests">
            <textarea
              value={form.researchInterests}
              onChange={set("researchInterests")}
              rows={3}
              placeholder="e.g. structural biology, cryo-EM, protein folding..."
              className="w-full border rounded-lg px-3 py-2 text-sm bg-background focus:outline-none focus:ring-2 focus:ring-primary resize-none"
            />
          </Field>

          <div className="flex justify-end pt-2">
            <Button type="submit" disabled={saving}>
              {saving ? "Saving..." : "Save Changes"}
            </Button>
          </div>
        </form>
      </div>
    </div>
  );
}
