"
I am a test resource that is not available, such as one that needs a server. SUnit signals a failure for it.

```smalltalk
DsAbsentResource isAvailable
```
"
Class {
	#name : 'DsAbsentResource',
	#superclass : 'TestResource',
	#category : 'Downstream-Tests',
	#package : 'Downstream-Tests'
}

{ #category : 'testing' }
DsAbsentResource >> isAvailable [

	^ false
]
