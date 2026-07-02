import { useState, useEffect } from "react";
import { useParams, useLocation } from "wouter";
import { useGetEquipment, useCreateEquipment, useUpdateEquipment, getGetEquipmentQueryKey } from "@workspace/api-client-react";
import { useQueryClient } from "@tanstack/react-query";
import Navbar from "@/components/Navbar";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useToast } from "@/hooks/use-toast";

const CATEGORIES = [
  "Microscopes", "Spectrometers", "PCR Machines", "Centrifuges", "3D Printers",
  "Laser Equipment", "Oscilloscopes", "Robotics", "Computing Hardware",
  "Environmental Sensors", "Imaging Systems", "Medical Devices", "Custom Laboratory Equipment"
];

const CONDITIONS = ["Excellent", "Very Good", "Good", "Fair", "Needs Calibration"];

type FormData = {
  title: string; manufacturer: string; modelNumber: string; category: string;
  description: string; condition: string; purchaseYear: string; calibrationStatus: string;
  accessories: string; dailyRate: string; weeklyRate: string; monthlyRate: string;
  depositAmount: string; shippingAvailable: boolean; pickupAvailable: boolean;
  location: string; requiredTraining: string; imageUrls: string;
};

const empty: FormData = {
  title: "", manufacturer: "", modelNumber: "", category: "Microscopes",
  description: "", condition: "Good", purchaseYear: "", calibrationStatus: "",
  accessories: "", dailyRate: "", weeklyRate: "", monthlyRate: "",
  depositAmount: "", shippingAvailable: false, pickupAvailable: true,
  location: "", requiredTraining: "", imageUrls: "",
};

export default function EquipmentForm() {
  const { id } = useParams<{ id?: string }>();
  const isEdit = !!id;
  const numId = parseInt(id ?? "0");
  const [, navigate] = useLocation();
  const { toast } = useToast();
  const qc = useQueryClient();

  const [form, setForm] = useState<FormData>(empty);
  const [submitting, setSubmitting] = useState(false);

  const { data: existing } = useGetEquipment(numId, { query: { enabled: isEdit && !!numId, queryKey: getGetEquipmentQueryKey(numId) } });

  useEffect(() => {
    if (existing && isEdit) {
      setForm({
        title: existing.title ?? "",
        manufacturer: existing.manufacturer ?? "",
        modelNumber: existing.modelNumber ?? "",
        category: existing.category ?? "Microscopes",
        description: existing.description ?? "",
        condition: existing.condition ?? "Good",
        purchaseYear: existing.purchaseYear?.toString() ?? "",
        calibrationStatus: existing.calibrationStatus ?? "",
        accessories: existing.accessories ?? "",
        dailyRate: existing.dailyRate?.toString() ?? "",
        weeklyRate: existing.weeklyRate?.toString() ?? "",
        monthlyRate: existing.monthlyRate?.toString() ?? "",
        depositAmount: existing.depositAmount?.toString() ?? "",
        shippingAvailable: existing.shippingAvailable ?? false,
        pickupAvailable: existing.pickupAvailable ?? true,
        location: existing.location ?? "",
        requiredTraining: existing.requiredTraining ?? "",
        imageUrls: (existing.imageUrls ?? []).join("\n"),
      });
    }
  }, [existing, isEdit]);

  const createEq = useCreateEquipment();
  const updateEq = useUpdateEquipment();

  const set = (k: keyof FormData) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) => {
    const val = e.target.type === "checkbox" ? (e.target as HTMLInputElement).checked : e.target.value;
    setForm(f => ({ ...f, [k]: val }));
  };

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!form.title || !form.description || !form.dailyRate || !form.depositAmount) {
      toast({ title: "Missing fields", description: "Fill in all required fields.", variant: "destructive" });
      return;
    }
    setSubmitting(true);
    try {
      const imageUrls = form.imageUrls.split("\n").map(s => s.trim()).filter(Boolean);
      const payload = {
        title: form.title, manufacturer: form.manufacturer, modelNumber: form.modelNumber,
        category: form.category, description: form.description, condition: form.condition,
        purchaseYear: form.purchaseYear ? parseInt(form.purchaseYear) : undefined,
        calibrationStatus: form.calibrationStatus, accessories: form.accessories,
        dailyRate: parseFloat(form.dailyRate), weeklyRate: form.weeklyRate ? parseFloat(form.weeklyRate) : undefined,
        monthlyRate: form.monthlyRate ? parseFloat(form.monthlyRate) : undefined,
        depositAmount: parseFloat(form.depositAmount), shippingAvailable: form.shippingAvailable,
        pickupAvailable: form.pickupAvailable, location: form.location,
        requiredTraining: form.requiredTraining, imageUrls,
      };

      if (isEdit) {
        await updateEq.mutateAsync({ id: numId, data: payload });
        qc.invalidateQueries({ queryKey: getGetEquipmentQueryKey(numId) });
        toast({ title: "Listing updated!" });
      } else {
        await createEq.mutateAsync({ data: payload });
        toast({ title: "Listing created!" });
      }
      navigate("/owner-dashboard");
    } catch {
      toast({ title: "Error", description: "Could not save listing.", variant: "destructive" });
    } finally {
      setSubmitting(false);
    }
  }

  const Field = ({ label, required, children }: { label: string; required?: boolean; children: React.ReactNode }) => (
    <div>
      <label className="text-sm font-medium text-foreground mb-1.5 block">
        {label} {required && <span className="text-destructive">*</span>}
      </label>
      {children}
    </div>
  );

  return (
    <div className="min-h-screen bg-background">
      <Navbar />
      <div className="container mx-auto px-4 py-8 max-w-3xl">
        <h1 className="text-2xl font-bold mb-8">{isEdit ? "Edit Listing" : "List Your Equipment"}</h1>

        <form onSubmit={handleSubmit} className="space-y-8">
          {/* Basic info */}
          <div className="bg-card border rounded-xl p-6 space-y-5">
            <h2 className="font-semibold text-lg border-b pb-3">Basic Information</h2>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
              <Field label="Equipment Name" required>
                <Input value={form.title} onChange={set("title")} placeholder="e.g. Zeiss LSM 880 Confocal Microscope" />
              </Field>
              <Field label="Category" required>
                <select value={form.category} onChange={set("category")} className="w-full border rounded-lg px-3 py-2 text-sm bg-background focus:outline-none focus:ring-2 focus:ring-primary">
                  {CATEGORIES.map(c => <option key={c}>{c}</option>)}
                </select>
              </Field>
              <Field label="Manufacturer">
                <Input value={form.manufacturer} onChange={set("manufacturer")} placeholder="e.g. Zeiss, Thermo Fisher" />
              </Field>
              <Field label="Model Number">
                <Input value={form.modelNumber} onChange={set("modelNumber")} placeholder="e.g. LSM 880" />
              </Field>
              <Field label="Condition" required>
                <select value={form.condition} onChange={set("condition")} className="w-full border rounded-lg px-3 py-2 text-sm bg-background focus:outline-none focus:ring-2 focus:ring-primary">
                  {CONDITIONS.map(c => <option key={c}>{c}</option>)}
                </select>
              </Field>
              <Field label="Purchase Year">
                <Input type="number" value={form.purchaseYear} onChange={set("purchaseYear")} placeholder="e.g. 2019" min="1900" max={new Date().getFullYear()} />
              </Field>
            </div>
            <Field label="Description" required>
              <textarea value={form.description} onChange={set("description")} rows={4}
                placeholder="Describe the equipment, its capabilities, and what it's best suited for..."
                className="w-full border rounded-lg px-3 py-2 text-sm bg-background focus:outline-none focus:ring-2 focus:ring-primary resize-none" />
            </Field>
          </div>

          {/* Pricing */}
          <div className="bg-card border rounded-xl p-6 space-y-5">
            <h2 className="font-semibold text-lg border-b pb-3">Pricing</h2>
            <div className="grid grid-cols-2 md:grid-cols-4 gap-5">
              <Field label="Daily Rate ($)" required>
                <Input type="number" value={form.dailyRate} onChange={set("dailyRate")} placeholder="0.00" min="0" step="0.01" />
              </Field>
              <Field label="Weekly Rate ($)">
                <Input type="number" value={form.weeklyRate} onChange={set("weeklyRate")} placeholder="0.00" min="0" step="0.01" />
              </Field>
              <Field label="Monthly Rate ($)">
                <Input type="number" value={form.monthlyRate} onChange={set("monthlyRate")} placeholder="0.00" min="0" step="0.01" />
              </Field>
              <Field label="Security Deposit ($)" required>
                <Input type="number" value={form.depositAmount} onChange={set("depositAmount")} placeholder="0.00" min="0" step="0.01" />
              </Field>
            </div>
          </div>

          {/* Logistics */}
          <div className="bg-card border rounded-xl p-6 space-y-5">
            <h2 className="font-semibold text-lg border-b pb-3">Logistics & Details</h2>
            <Field label="Location">
              <Input value={form.location} onChange={set("location")} placeholder="e.g. MIT Building 68, Cambridge MA" />
            </Field>
            <div className="flex gap-6">
              <label className="flex items-center gap-2 text-sm cursor-pointer">
                <input type="checkbox" checked={form.pickupAvailable} onChange={set("pickupAvailable")} className="rounded" />
                Pickup available
              </label>
              <label className="flex items-center gap-2 text-sm cursor-pointer">
                <input type="checkbox" checked={form.shippingAvailable} onChange={set("shippingAvailable")} className="rounded" />
                Shipping available
              </label>
            </div>
            <Field label="Calibration Status">
              <Input value={form.calibrationStatus} onChange={set("calibrationStatus")} placeholder="e.g. Calibrated Dec 2024, annual calibration required" />
            </Field>
            <Field label="Included Accessories">
              <Input value={form.accessories} onChange={set("accessories")} placeholder="e.g. 5 objective lenses, immersion oil, dust covers" />
            </Field>
            <Field label="Required Training / Certifications">
              <Input value={form.requiredTraining} onChange={set("requiredTraining")} placeholder="e.g. Completion of confocal microscopy workshop" />
            </Field>
            <Field label="Image URLs (one per line)">
              <textarea value={form.imageUrls} onChange={set("imageUrls")} rows={3}
                placeholder="https://example.com/image1.jpg&#10;https://example.com/image2.jpg"
                className="w-full border rounded-lg px-3 py-2 text-sm bg-background focus:outline-none focus:ring-2 focus:ring-primary resize-none font-mono text-xs" />
            </Field>
          </div>

          <div className="flex gap-3 justify-end">
            <Button type="button" variant="outline" onClick={() => navigate("/owner-dashboard")}>Cancel</Button>
            <Button type="submit" disabled={submitting}>
              {submitting ? "Saving..." : isEdit ? "Update Listing" : "Create Listing"}
            </Button>
          </div>
        </form>
      </div>
    </div>
  );
}
