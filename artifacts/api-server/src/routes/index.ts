import { Router, type IRouter } from "express";
import healthRouter from "./health";
import usersRouter from "./users";
import equipmentRouter from "./equipment";
import rentalsRouter from "./rentals";
import messagesRouter from "./messages";
import categoriesRouter from "./categories";
import favoritesRouter from "./favorites";
import analyticsRouter from "./analytics";
import notificationsRouter from "./notifications";
import paymentsRouter from "./payments";

const router: IRouter = Router();

router.use(healthRouter);
router.use(notificationsRouter); // before users so /users/me/trust-score matches before /users/:id
router.use(paymentsRouter);
router.use(usersRouter);
router.use(equipmentRouter);
router.use(rentalsRouter);
router.use(messagesRouter);
router.use(categoriesRouter);
router.use(favoritesRouter);
router.use(analyticsRouter);

export default router;
