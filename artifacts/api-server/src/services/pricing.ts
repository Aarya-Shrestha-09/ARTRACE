export interface PricingInput {
  dailyRate: number;
  weeklyRate?: number | null;
  monthlyRate?: number | null;
  depositAmount: number;
  totalDays: number;
  shippingAvailable?: boolean;
  shippingRequested?: boolean;
  taxRate?: number; // 0-1, e.g. 0.08 for 8%
  couponDiscount?: number; // flat $ off
}

export interface PricingBreakdown {
  dailyRate: number;
  totalDays: number;
  subtotal: number;
  weeklyDiscount: number;
  monthlyDiscount: number;
  effectiveRate: number;
  platformFee: number;
  platformFeeRate: number;
  processingFee: number;
  shippingFee: number;
  taxAmount: number;
  taxRate: number;
  depositAmount: number;
  couponDiscount: number;
  total: number;
  ownerReceives: number;
}

const PLATFORM_FEE_RATE = 0.05;       // 5%
const PROCESSING_FEE_RATE = 0.029;    // 2.9%
const PROCESSING_FEE_FIXED = 0.30;    // $0.30
const SHIPPING_FEE_DEFAULT = 45;      // $45 flat

export function calculatePricing(input: PricingInput): PricingBreakdown {
  const {
    dailyRate,
    weeklyRate,
    monthlyRate,
    depositAmount,
    totalDays,
    shippingRequested = false,
    taxRate = 0,
    couponDiscount = 0,
  } = input;

  // Determine best rate
  let subtotal = dailyRate * totalDays;
  let weeklyDiscount = 0;
  let monthlyDiscount = 0;

  if (totalDays >= 28 && monthlyRate) {
    const months = totalDays / 30;
    const monthlySubtotal = monthlyRate * months;
    monthlyDiscount = Math.max(0, subtotal - monthlySubtotal);
    subtotal = monthlySubtotal;
  } else if (totalDays >= 7 && weeklyRate) {
    const weeks = totalDays / 7;
    const weeklySubtotal = weeklyRate * weeks;
    weeklyDiscount = Math.max(0, subtotal - weeklySubtotal);
    subtotal = weeklySubtotal;
  }

  const effectiveRate = subtotal / totalDays;

  // Apply coupon
  const discountedSubtotal = Math.max(0, subtotal - couponDiscount);

  const platformFee = round(discountedSubtotal * PLATFORM_FEE_RATE);
  const shippingFee = shippingRequested ? SHIPPING_FEE_DEFAULT : 0;
  const taxableAmount = discountedSubtotal + shippingFee;
  const taxAmount = round(taxableAmount * taxRate);
  const preTotalNoProcessing = discountedSubtotal + platformFee + shippingFee + taxAmount;
  const processingFee = round(preTotalNoProcessing * PROCESSING_FEE_RATE + PROCESSING_FEE_FIXED);
  const total = round(preTotalNoProcessing + processingFee + depositAmount);

  // Owner receives subtotal minus platform fee (after processing fees deducted from platform side)
  const ownerReceives = round(discountedSubtotal - platformFee);

  return {
    dailyRate,
    totalDays,
    subtotal: round(subtotal),
    weeklyDiscount: round(weeklyDiscount),
    monthlyDiscount: round(monthlyDiscount),
    effectiveRate: round(effectiveRate),
    platformFee,
    platformFeeRate: PLATFORM_FEE_RATE,
    processingFee,
    shippingFee,
    taxAmount,
    taxRate,
    depositAmount,
    couponDiscount: round(couponDiscount),
    total,
    ownerReceives,
  };
}

function round(n: number) {
  return Math.round(n * 100) / 100;
}
