package org.osgi.framework;
public interface BundleContext {
  ServiceRegistration registerService(String c, Object s, java.util.Dictionary p);
  Object getService(ServiceReference r);
  ServiceReference[] getServiceReferences(String c, String f) throws InvalidSyntaxException;
  ServiceReference getServiceReference(String c);
}
