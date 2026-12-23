"
I load a change to Pharo in an image that is already in use, as Iceberg does when somebody changes the branch: the packages that the change touches are read from a folder in Tonel, and only what differs from the image is loaded.

A new image that has the change never went through this step. What the image held before stays: an instance, a value of a class variable, a registration, a method compiled for the class as it was.

All packages load in one step, because a method can move from one to another.

```smalltalk
(DsChange folder: '/tmp/change' asFileReference)
	unload: 'Gone-Package';
	load: 'Changed-Package';
	apply
```
"
Class {
	#name : 'DsChange',
	#superclass : 'Object',
	#instVars : [
		'folder',
		'loader'
	],
	#category : 'Downstream-Runner',
	#package : 'Downstream-Runner'
}

{ #category : 'instance creation' }
DsChange class >> folder: aFileReference [

	^ self new
		  folder: aFileReference;
		  yourself
]

{ #category : 'loading' }
DsChange >> apply [

	loader load
]

{ #category : 'private' }
DsChange >> definitionsOf: aString [

	^ (TonelReader on: folder fileName: aString) definitions
]

{ #category : 'accessing' }
DsChange >> folder: aFileReference [

	folder := aFileReference
]

{ #category : 'initialization' }
DsChange >> initialize [

	super initialize.
	loader := MCPackageLoader new
]

{ #category : 'loading' }
DsChange >> load: aString [

	loader updatePackage: (MCPackage named: aString) withSnapshot: (MCSnapshot fromDefinitions: (self definitionsOf: aString))
]

{ #category : 'loading' }
DsChange >> unload: aString [

	loader unloadPackage: (MCPackage named: aString)
]
