import axiosClient from "./axiosClient";

export const getAvailabilityOverview = async () => {
  const response = await axiosClient.get("/admin/driver-availability-requests/overview");
  return response.data;
};

export const askDriverAvailability = async (driverId) => {
  const response = await axiosClient.post("/admin/driver-availability-requests", {
    driver_id: driverId,
  });
  return response.data;
};
