import axiosClient from "./axiosClient";

export const listDriverApplications = async ({ status, driver_id, page = 1, limit = 50 } = {}) => {
  const params = { page, limit };
  if (status) params.status = status;
  if (driver_id?.trim()) params.driver_id = driver_id.trim();
  const response = await axiosClient.get("/admin/driver-applications", { params });
  return response.data;
};

export const getDriverApplication = async (userId) => {
  const response = await axiosClient.get(`/admin/driver-applications/${userId}`);
  return response.data;
};

export const getDriverApplicationLicensePhotoUrl = async (userId) => {
  const response = await axiosClient.get(`/admin/driver-applications/${userId}/license-photo`);
  return response.data;
};

export const getDriverApplicationSelfieUrl = async (userId) => {
  const response = await axiosClient.get(`/admin/driver-applications/${userId}/selfie`);
  return response.data;
};

export const approveDriverApplication = async (userId) => {
  const response = await axiosClient.post(`/admin/driver-applications/${userId}/approve`);
  return response.data;
};

export const rejectDriverApplication = async (userId, reason) => {
  const response = await axiosClient.post(`/admin/driver-applications/${userId}/reject`, { reason });
  return response.data;
};
