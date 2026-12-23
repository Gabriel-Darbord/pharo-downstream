"
I give my subclasses a journal in memory, and read back what was written to it.

```smalltalk
journal event: 'finished'.
self assert: self eventNames equals: #( 'finished' )
```
"
Class {
	#name : 'DsJournalingTest',
	#superclass : 'TestCase',
	#instVars : [
		'written',
		'journal'
	],
	#category : 'Downstream-Tests',
	#package : 'Downstream-Tests'
}

{ #category : 'testing' }
DsJournalingTest class >> isAbstract [

	^ self = DsJournalingTest
]

{ #category : 'accessing' }
DsJournalingTest >> eventNames [

	^ self events collect: [ :each | each at: 'event' ]
]

{ #category : 'accessing' }
DsJournalingTest >> events [
	"What was written, one dictionary per line."

	^ written contents lines collect: [ :each | STONJSON fromString: each ]
]

{ #category : 'accessing' }
DsJournalingTest >> eventsNamed: aString [

	^ self events select: [ :each | (each at: 'event') = aString ]
]

{ #category : 'running' }
DsJournalingTest >> setUp [

	super setUp.
	written := WriteStream on: String new.
	journal := DsJournal on: written
]
