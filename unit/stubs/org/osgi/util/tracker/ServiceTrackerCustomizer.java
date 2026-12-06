package org.osgi.util.tracker;
import org.osgi.framework.ServiceReference;
public interface ServiceTrackerCustomizer {
  Object addingService(ServiceReference r);
  void modifiedService(ServiceReference r, Object s);
  void removedService(ServiceReference r, Object s);
}
