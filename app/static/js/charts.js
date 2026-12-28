document.addEventListener('DOMContentLoaded',()=>{
  if(!window.Chart||!window.pennyCharts)return;
  const data=window.pennyCharts;
  const sym=data.currencySymbol||'₹';
  const locale=data.currencyCode==='INR'?'en-IN':'en-US';
  const fmt=v=>`${sym} ${Number(v).toLocaleString(locale,{minimumFractionDigits:2})}`;
  const cash=document.getElementById('cashflowChart');
  if(cash)new Chart(cash,{type:'bar',data:{labels:data.labels,datasets:[{label:'Income',data:data.income,backgroundColor:'#5b9a76',borderRadius:5,maxBarThickness:20},{label:'Expenses',data:data.expenses,backgroundColor:'#e0a183',borderRadius:5,maxBarThickness:20}]},options:{responsive:true,maintainAspectRatio:false,plugins:{legend:{display:false},tooltip:{callbacks:{label:c=>`${c.dataset.label}: ${fmt(c.raw)}`}}},scales:{x:{grid:{display:false},ticks:{color:'#6d7a72',font:{family:'DM Sans',size:11}},border:{display:false}},y:{beginAtZero:true,grid:{color:'#eff2ef'},ticks:{color:'#6d7a72',font:{family:'DM Sans',size:11},callback:v=>v>=1000?`${sym}${(v/1000).toFixed(0)}k`:`${sym}${v}`},border:{display:false}}}}});
  const category=document.getElementById('categoryChart');
  if(category&&data.categoryLabels.length)new Chart(category,{type:'doughnut',data:{labels:data.categoryLabels,datasets:[{data:data.categoryValues,backgroundColor:['#438967','#e4a57b','#8b9fc1','#c3a4bd','#c6b36d','#7bb7aa','#ce8881'],borderWidth:3,borderColor:'#fff',hoverOffset:3}]},options:{responsive:true,maintainAspectRatio:false,cutout:'76%',plugins:{legend:{display:false},tooltip:{callbacks:{label:c=>`${c.label}: ${fmt(c.raw)}`}}}}});
});
