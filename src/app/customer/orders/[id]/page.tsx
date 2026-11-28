"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { Header } from "@/components/Header";
import { ProtectedPage } from "@/components/ProtectedPage";
import { apiRequest } from "@/lib/api";
import { formatMoney } from "@/lib/format";
type OrderDetail={id:string;status:string;payment_status:string|null;total_amount:string|number;shipping_address:string;created_at:string;items:{product_id:string;product_name:string;quantity:number;unit_price:string|number}[]};
const money=formatMoney;
export default function OrderDetailPage(){
 const {id}=useParams<{id:string}>();const [order,setOrder]=useState<OrderDetail|null>(null);const [error,setError]=useState("");const [paymentNotice,setPaymentNotice]=useState("");
 useEffect(()=>{
  const paymentResult=new URLSearchParams(window.location.search).get("payment");
  apiRequest<OrderDetail>(`/api/orders/${id}`).then((currentOrder)=>{
   setOrder(currentOrder);
   if(paymentResult){
    window.sessionStorage.removeItem("dermasphere-checkout-request-id");
    if(currentOrder.payment_status==="paid")setPaymentNotice("Payment confirmed by SSLCOMMERZ.");
    else if(currentOrder.payment_status==="initiated")setPaymentNotice("Payment is still being confirmed. Refresh this page shortly to see its verified status.");
    else if(currentOrder.payment_status==="review_required")setPaymentNotice("Payment needs manual review. Please contact support before placing another order.");
    else setPaymentNotice(`Payment status: ${currentOrder.payment_status?.replaceAll("_"," ")??"not available"}.`);
   }
  }).catch((e:Error)=>setError(e.message));
 },[id]);
 return <ProtectedPage role="customer"><Header/><main className="shop-page"><div className="shop-page-heading"><span className="eyebrow">Order details</span><h1>{order?`Order #${order.id.slice(0,8)}`:"Your order"}</h1><Link className="text-link" href="/customer/orders">← Back to order history</Link></div>{paymentNotice&&<p className="inline-notice" role="status">{paymentNotice}</p>}{error&&<p className="form-error" role="alert">{error}</p>}{order&&<section className="order-detail-card"><div className="order-detail-head"><span className={`status-pill status-${order.status.toLowerCase()}`}>{order.status}</span><span>Placed {new Date(order.created_at).toLocaleDateString()}</span></div>{order.payment_status&&<p><b>Payment status:</b> {order.payment_status.replaceAll("_"," ")}</p>}<h2>Items</h2>{order.items.map((item,index)=><div className="order-detail-item" key={`${item.product_id}-${index}`}><Link href={`/products/${item.product_id}`}>{item.product_name}</Link><span>Qty {item.quantity}</span><b>{money(Number(item.unit_price)*item.quantity)}</b></div>)}<div className="checkout-total"><span>Total</span><b>{money(order.total_amount)}</b></div><h2>Delivery address</h2><p>{order.shipping_address}</p></section>}</main></ProtectedPage>;
}
