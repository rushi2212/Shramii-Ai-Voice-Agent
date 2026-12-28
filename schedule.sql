SELECT t.name AS technician, s.slot || ':00' AS start_time, c.name AS customer, s.status, s.reason
FROM schedule s JOIN technicians t ON t.id=s.tech JOIN customers c ON c.id=s.customer
WHERE s.day=(now() AT TIME ZONE 'Asia/Kolkata')::date + 1
ORDER BY t.name,s.slot;
