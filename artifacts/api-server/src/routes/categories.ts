import { Router } from "express";
import { db, equipmentTable } from "@workspace/db";
import { sql, eq } from "drizzle-orm";
import { logger } from "../lib/logger";

const router = Router();

const CATEGORIES = [
  { id: 1, name: "Microscopes", slug: "microscopes", icon: "microscope" },
  { id: 2, name: "Spectrometers", slug: "spectrometers", icon: "activity" },
  { id: 3, name: "PCR Machines", slug: "pcr-machines", icon: "zap" },
  { id: 4, name: "Centrifuges", slug: "centrifuges", icon: "refresh-cw" },
  { id: 5, name: "3D Printers", slug: "3d-printers", icon: "layers" },
  { id: 6, name: "Laser Equipment", slug: "laser-equipment", icon: "target" },
  { id: 7, name: "Oscilloscopes", slug: "oscilloscopes", icon: "trending-up" },
  { id: 8, name: "Robotics", slug: "robotics", icon: "cpu" },
  { id: 9, name: "Computing Hardware", slug: "computing-hardware", icon: "server" },
  { id: 10, name: "Environmental Sensors", slug: "environmental-sensors", icon: "thermometer" },
  { id: 11, name: "Imaging Systems", slug: "imaging-systems", icon: "camera" },
  { id: 12, name: "Medical Devices", slug: "medical-devices", icon: "heart" },
  { id: 13, name: "Custom Laboratory Equipment", slug: "custom-laboratory-equipment", icon: "flask" },
];

// GET /api/categories
router.get("/categories", async (req, res) => {
  try {
    const counts = await db.select({
      category: equipmentTable.category,
      count: sql<number>`count(*)`,
    }).from(equipmentTable).groupBy(equipmentTable.category);

    const countMap = Object.fromEntries(counts.map(c => [c.category, Number(c.count)]));

    return res.json(CATEGORIES.map(cat => ({
      ...cat,
      count: countMap[cat.name] ?? 0,
    })));
  } catch (err) {
    logger.error({ err }, "GET /categories failed");
    return res.status(500).json({ error: "Internal server error" });
  }
});

export default router;
