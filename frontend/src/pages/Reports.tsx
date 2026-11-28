import { Download, FileBarChart2, FileSpreadsheet } from "lucide-react";
import { toast } from "sonner";
import { download } from "@/api/client";
import { PageHeader } from "@/components/ui";

const REPORTS = [
  { name: "loads", title: "Load register", text: "Every shipment with lane, rate, rate-per-mile and delivery timestamps." },
  { name: "drivers", title: "Driver roster & HOS", text: "Availability, Hours of Service clocks, safety and on-time metrics." },
  { name: "driver_performance", title: "Driver performance", text: "Composite scores, tiers and coaching recommendations." },
  { name: "trucks", title: "Tractor fleet", text: "Status, odometer, miles since service and service dates." },
  { name: "maintenance_forecast", title: "Predictive maintenance", text: "Risk scores, failure probability and recommended actions." },
  { name: "maintenance", title: "Maintenance history", text: "Scheduled and completed work with costs and vendors." },
  { name: "fuel", title: "Fuel transactions", text: "Gallons, price, cost and odometer for every fill-up." },
  { name: "incidents", title: "Incident log", text: "All roadside events with severity and resolution notes." },
  { name: "trailers", title: "Trailer fleet", text: "Type, capacity, status and inspection due dates." },
];

export default function Reports() {
  const get = async (name: string) => {
    try {
      await download(`/reports/${name}.csv`, `fleetmind_${name}_${new Date().toISOString().slice(0, 10)}.csv`);
      toast.success("Report downloaded");
    } catch (e) {
      toast.error((e as Error).message);
    }
  };
  return (
    <>
      <PageHeader title="Reports" icon={<FileBarChart2 className="h-5 w-5" />} subtitle="Export operational data as CSV for Excel, BI tools or audits." />
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {REPORTS.map((r) => (
          <div key={r.name} className="card flex flex-col p-5">
            <div className="grid h-10 w-10 place-items-center rounded-xl bg-ok/10 text-ok"><FileSpreadsheet className="h-5 w-5" /></div>
            <p className="mt-4 font-semibold">{r.title}</p>
            <p className="mt-1 flex-1 text-sm text-muted">{r.text}</p>
            <button className="btn-ghost mt-4" onClick={() => get(r.name)}><Download className="h-4 w-4" /> Download CSV</button>
          </div>
        ))}
      </div>
    </>
  );
}
